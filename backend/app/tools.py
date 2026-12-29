from datetime import timedelta
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from .db import cfg, engine, one, owned, query, rows
from .github import github
from .knowledge import retrieve
from .logs import redact, search
from .resources import Strict


class Empty(Strict):
    pass


class LogQuery(Strict):
    level: Literal["", "WARN", "INFO", "ERROR", "FATAL", "CRITICAL", "DEBUG"] = ""
    exception: str = Field(default="", max_length=150)
    keyword: str = Field(default="", max_length=100)
    start: AwareDatetime | None = None
    end: AwareDatetime | None = None


class Terms(Strict):
    query: str = Field(min_length=1, max_length=500, pattern=r"\w")


class Change(Strict):
    sha: str = Field(pattern="^[a-f0-9]{40}$")


class Source(BaseModel, extra="allow"):
    text: str = Field(max_length=4000)


class Result(BaseModel):
    evidence: dict[str, Source]
    summary: str = Field(max_length=3000)


registry = {
    "get_incident_context": (Empty, "Review service, severity and environment"),
    "search_logs": (
        LogQuery,
        "Inspect log samples in the incident window. Undated samples are marked.",
    ),
    "get_error_summary": (Empty, "Group exceptions, frequencies and timeline"),
    "search_runbooks": (Terms, "Find supporting troubleshooting documentation"),
    "search_similar_incidents": (Terms, "Look up human-confirmed resolutions"),
    "get_recent_commits": (Empty, "List recent changes as possible leads"),
    "get_commit_diff": (Change, "Inspect files changed by a previously listed SHA"),
}
definitions = [
    {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": model.model_json_schema(),
        },
    }
    for name, (model, desc) in registry.items()
]


def invoke(uid, i, mode, name, args, known, metrics, strategy="hybrid"):
    with engine.connect() as c:
        query(c, "SET TRANSACTION READ ONLY")
        query(
            c,
            "SELECT set_config('statement_timeout',:timeout,true)",
            timeout=str(cfg.tool_timeout * 1000),
        )
        owned(c, uid, "incident", i["id"])
        p = owned(c, uid, "project", i["project_id"])
        if name == "get_incident_context":
            return Result(
                evidence={
                    f"CTX-{i['id']}": {
                        "text": redact(
                            str(
                                {
                                    k: i[k]
                                    for k in (
                                        "service",
                                        "environment",
                                        "severity",
                                        "occurred_at",
                                        "description",
                                    )
                                }
                            )
                        )[:1800]
                    }
                },
                summary="Reported incident context",
            )
        if name in ("get_error_summary", "search_logs"):
            delta = timedelta(minutes=i["window_minutes"])
            start = i["occurred_at"] - delta
            end = i["occurred_at"] + delta
            if isinstance(args, LogQuery):
                start = max(start, args.start or start)
                end = min(end, args.end or end)
            filters = (
                {"q": args.keyword, "level": args.level, "exception": args.exception}
                if isinstance(args, LogQuery)
                else {}
            )
            data = search(c, i, start=start, end=end, limit=6, **filters)
            samples = data.pop("entries")
            if name == "get_error_summary" and data["groups"]:
                samples = rows(
                    c,
                    "SELECT * FROM log_entries WHERE incident_id=:id AND id=ANY(:ids)",
                    id=i["id"],
                    ids=[g["sample_id"] for g in data["groups"][:6]],
                )
            if not samples and not (
                isinstance(args, LogQuery) and (args.start or args.end)
            ):
                samples = search(c, i, limit=6, undated=True, **filters)["entries"]
            sources = {
                f"LOG-{r['id']}": {
                    "text": (r["message"] + "\n" + r["stack"])[:900],
                    "level": r["level"],
                    "timestamp": r["timestamp"],
                    "trace": r["trace_id"],
                }
                for r in samples
            }
            return Result(
                evidence=sources,
                summary=str(data)[:2200]
                if name == "get_error_summary"
                else f"{len(samples)} samples",
            )
        if name == "search_runbooks":
            docs = retrieve(
                c,
                uid,
                p["id"],
                redact(args.query),
                strategy,
                mode=mode,
                metrics=metrics,
            )
            return Result(
                evidence={
                    f"DOC-{r['id']}": r | {"text": r["text"][:1400]} for r in docs
                },
                summary=f"{len(docs)} candidate passages. Check relevance.",
            )
        if name == "search_similar_incidents":
            matches = rows(
                c,
                """SELECT i.id,i.title,r.diagnosis,r.resolution FROM confirmed_resolutions r JOIN incidents i ON i.id=r.incident_id
            WHERE i.project_id=:p AND i.id<>:id AND r.confirmed_at<=:t AND (i.service=:s OR to_tsvector('simple',i.title||' '||r.diagnosis) @@ plainto_tsquery('simple',:q))
            ORDER BY (i.service=:s) DESC,r.confirmed_at DESC LIMIT 3""",
                id=i["id"],
                p=p["id"],
                q=args.query,
                s=i["service"],
                t=i["occurred_at"],
            )
            return Result(
                evidence={
                    f"INCIDENT-{r['id']}": {
                        "text": redact(
                            r["title"]
                            + " · "
                            + r["diagnosis"]
                            + " · "
                            + r["resolution"]
                        )[:1000]
                    }
                    for r in matches
                },
                summary=f"{len(matches)} confirmed resolutions",
            )
        sha = args.sha if name == "get_commit_diff" else None
        if sha and not any(r.get("sha") == sha for r in known.values()):
            raise ValueError("Unlisted commit")
        private = bool(
            cfg.github_owner_email
            and one(c, "SELECT email FROM users WHERE id=:u", u=uid)["email"]
            == cfg.github_owner_email
        )
        items = github(i, i["repository"] or p["repository"], mode, sha, private)
        return Result(
            evidence={
                ("COMMIT-" + r["sha"][:12] + ("-diff" if sha else "")): {
                    "text": r["message"] + "\n" + r.get("patch", ""),
                    "sha": r["sha"],
                    "timestamp": r["date"],
                    "link": r.get("link"),
                    "mode": mode,
                }
                for r in items
            },
            summary=f"{len(items)} changes ({mode}). Timing alone does not establish cause.",
        )
