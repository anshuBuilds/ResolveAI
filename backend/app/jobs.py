import json
import threading
import time
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse

from .agent import investigate
from .auth import User
from .db import cfg, engine, one, owned, query, rows
from .export import download
from .reports import offline, validate

router = APIRouter(tags=["Investigations"])


def event(c, id, kind, detail):
    query(
        c,
        "INSERT INTO investigation_events(investigation_id,kind,detail) VALUES(:i,:k,:d)",
        i=id,
        k=kind,
        d=detail,
    )


class Cancelled(Exception):
    pass


def finish(c, id, status, detail):
    run = one(
        c,
        "UPDATE investigations SET status=:s,finished_at=now() WHERE id=:i RETURNING incident_id",
        s=status,
        i=id,
    )
    query(
        c,
        "UPDATE incidents SET status=:s WHERE id=:i",
        s="Investigated" if status in ("completed", "partial") else "Open",
        i=run["incident_id"],
    )
    event(c, id, "Investigation " + status, detail)


def execute(run):
    id = run["id"]
    start = time.monotonic()
    metrics = {}

    def check():
        with engine.connect() as c:
            if (
                one(c, "SELECT status FROM investigations WHERE id=:id", id=id)[
                    "status"
                ]
                != "running"
            ):
                raise Cancelled()
        remaining = cfg.deadline - (time.monotonic() - start)
        if remaining <= 0:
            raise TimeoutError
        return remaining

    def record(kind, detail, evidence=None, tool=None):
        check()
        with engine.begin() as c:
            if (
                one(
                    c,
                    "SELECT status FROM investigations WHERE id=:id FOR UPDATE",
                    id=id,
                )["status"]
                != "running"
            ):
                raise Cancelled()
            event(c, id, kind, detail)
            for code, source in (evidence or {}).items():
                query(
                    c,
                    "INSERT INTO evidence VALUES(:id,:code,cast(:s AS jsonb)) ON CONFLICT DO NOTHING",
                    id=id,
                    code=code,
                    s=json.dumps(source, default=str),
                )
            if tool:
                query(
                    c,
                    "INSERT INTO tool_executions(investigation_id,name,args,duration_ms,success,result) VALUES(:id,:name,cast(:args AS jsonb),:ms,:ok,cast(:result AS jsonb))",
                    id=id,
                    **tool,
                )

    with engine.connect() as c:
        item = one(
            c,
            "SELECT i.*,p.user_id FROM incidents i JOIN projects p ON p.id=i.project_id WHERE i.id=:i",
            i=run["incident_id"],
        )
    try:
        report = investigate(
            item.pop("user_id"), item, run["mode"], record, check, metrics
        )
    except Cancelled:
        return
    except Exception as exc:
        report = offline(
            item,
            {},
            f"Investigation interrupted ({type(exc).__name__}). Review sources and retry.",
        )
    with engine.begin() as c:
        evidence = {
            r["code"]: r["source"]
            for r in rows(
                c, "SELECT code,source FROM evidence WHERE investigation_id=:id", id=id
            )
        }
        validate(report, evidence)
        if (
            one(c, "SELECT status FROM investigations WHERE id=:id FOR UPDATE", id=id)[
                "status"
            ]
            != "running"
        ):
            return
        query(
            c,
            "INSERT INTO investigation_reports VALUES(:id,cast(:r AS jsonb),cast(:m AS jsonb),now())",
            id=id,
            r=report.model_dump_json(),
            m=json.dumps(metrics),
        )
        event(c, id, "Report generated", report.confidence + " confidence")
        finish(
            c,
            id,
            "completed" if report.probable_root_cause else "partial",
            report.summary,
        )


def process():
    with engine.begin() as c:
        runs = rows(
            c,
            "SELECT * FROM investigations WHERE status='queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED",
        )
        if not runs:
            return False
        run = runs[0]
        query(
            c,
            "UPDATE investigations SET status='running',started_at=now() WHERE id=:id",
            id=run["id"],
        )
        event(c, run["id"], "Investigation started", run["mode"])
    try:
        execute(run)
    except Exception as exc:
        with engine.begin() as c:
            if (
                one(
                    c,
                    "SELECT status FROM investigations WHERE id=:id FOR UPDATE",
                    id=run["id"],
                )["status"]
                == "running"
            ):
                finish(c, run["id"], "failed", type(exc).__name__)
    return True


@asynccontextmanager
async def lifespan(app):
    with engine.begin() as c:
        query(c, "UPDATE documents SET status='failed' WHERE status='processing'")
        for run in rows(
            c, "SELECT id FROM investigations WHERE status='running' FOR UPDATE"
        ):
            finish(
                c, run["id"], "failed", "Server restarted. Start another investigation."
            )
    stop = threading.Event()

    def worker():
        while not stop.wait(0.45):
            try:
                process()
            except Exception:
                stop.wait(3)

    workers = [
        threading.Thread(target=worker, daemon=True) for _ in range(cfg.concurrency)
    ]
    for t in workers:
        t.start()
    yield
    stop.set()
    for t in workers:
        t.join(1)


@router.post("/incidents/{id}/investigations", status_code=202)
def start(
    id: int, uid: User, idempotency_key: str | None = Header(None, max_length=128)
):
    with engine.begin() as c:
        item = owned(c, uid, "incident", id)
        if owned(c, uid, "project", item["project_id"])["archived"]:
            raise HTTPException(409, "Archived project")
        locked = one(c, "SELECT status FROM incidents WHERE id=:i FOR UPDATE", i=id)
        found = rows(
            c,
            "SELECT * FROM investigations WHERE incident_id=:i AND (request_key=:k OR status IN ('running','queued')) ORDER BY id DESC LIMIT 1",
            i=id,
            k=idempotency_key,
        )
        if found:
            return found[0]
        if locked["status"] == "Resolved":
            raise HTTPException(409, "Incident already resolved")
        query(c, "UPDATE incidents SET status='Investigating' WHERE id=:i", i=id)
        return one(
            c,
            "INSERT INTO investigations(incident_id,mode,status,request_key) VALUES(:i,:m,'queued',:k) RETURNING *",
            i=id,
            m=cfg.mode,
            k=idempotency_key,
        )


@router.post("/investigations/{id}/cancel")
def cancel(id: int, uid: User):
    with engine.begin() as c:
        owned(c, uid, "investigation", id)
        if one(c, "SELECT status FROM investigations WHERE id=:id FOR UPDATE", id=id)[
            "status"
        ] not in ("queued", "running"):
            raise HTTPException(409, "Already finished")
        finish(c, id, "cancelled", "Cancelled by user")
        return {"status": "cancelled"}


@router.get("/investigations/{id}")
def detail(id: int, uid: User):
    with engine.connect() as c:
        run = owned(c, uid, "investigation", id)
        run["incident"] = owned(c, uid, "incident", run["incident_id"])
        for key, table, sort in (
            ("events", "investigation_events", "id"),
            ("tools", "tool_executions", "id"),
            ("evidence", "evidence", "code"),
        ):
            run[key] = rows(
                c,
                f"SELECT * FROM {table} WHERE investigation_id=:id ORDER BY {sort}",
                id=id,
            )
        return run | next(
            iter(
                rows(
                    c,
                    "SELECT report,metrics FROM investigation_reports WHERE investigation_id=:id",
                    id=id,
                )
            ),
            {},
        )


@router.get("/investigations/{id}/report")
def get_report(id: int, uid: User, format: Literal["json", "md", "pdf"] = "json"):
    with engine.connect() as c:
        run = owned(c, uid, "investigation", id)
        report = one(
            c,
            "SELECT report FROM investigation_reports WHERE investigation_id=:id",
            id=id,
        )["report"]
        if format == "json":
            return report
        return download(
            run,
            report,
            rows(
                c,
                "SELECT * FROM evidence WHERE investigation_id=:id ORDER BY code",
                id=id,
            ),
            format,
        )


@router.get("/investigations/{id}/events")
def stream(id: int, uid: User, request: Request):
    with engine.connect() as c:
        owned(c, uid, "investigation", id)

    def replay():
        cursor = int(request.headers.get("last-event-id", 0))
        for _ in range(120):
            with engine.connect() as c:
                state = owned(c, uid, "investigation", id)["status"]
                events = rows(
                    c,
                    "SELECT * FROM investigation_events WHERE investigation_id=:id AND id>:cursor ORDER BY id",
                    id=id,
                    cursor=cursor,
                )
            for e in events:
                cursor = e["id"]
                yield f"id: {cursor}\ndata: {json.dumps(e, default=str)}\n\n"
            if state not in ("running", "queued"):
                yield "event: done\ndata: {}\n\n"
                break
            yield ": keepalive\n\n"
            time.sleep(1)

    return StreamingResponse(replay(), media_type="text/event-stream")
