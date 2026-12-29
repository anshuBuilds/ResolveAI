from datetime import timedelta

from .db import cfg, engine, owned
from .logs import redact, search
from .reports import synthesize


def investigate(uid, i, mode, record, check, metrics):
    with engine.connect() as c:
        owned(c, uid, "incident", i["id"])
        window = timedelta(minutes=i["window_minutes"])
        logs = search(
            c,
            i,
            start=i["occurred_at"] - window,
            end=i["occurred_at"] + window,
            limit=10,
        )
        if not logs["entries"]:
            logs = search(c, i, limit=10)
    evidence = {
        f"LOG-{r['id']}": dict(
            text=r["message"][:500], level=r["level"], timestamp=r["timestamp"]
        )
        for r in logs["entries"]
    }
    record("Evidence collected", str(len(evidence)), evidence)
    check()
    return synthesize(
        {k: redact(v) for k, v in i.items()}, evidence, mode, metrics, cfg.tool_timeout
    )
