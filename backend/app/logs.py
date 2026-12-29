import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import ijson
from fastapi import APIRouter, HTTPException, UploadFile
from sqlalchemy import text

from .auth import User
from .db import cfg, engine, owned, rows
from .resources import Limit, Offset

router = APIRouter(tags=["Logs"])
DATE = re.compile(
    r"(\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?)"
)
LEVEL = re.compile(r"\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\b", re.I)
EXCEPTION = re.compile(r"\b(?:[\w$]+\.)*([A-Za-z]\w*(?:Error|Exception|Timeout))\b")
SECRET = re.compile(
    r"""(?i)(?:authorization|cookie|x-api-key|api[_-]?key|password|passwd|secret|(?:access[_-]?)?token|email|address|user(?:name)?|phone|full[_-]?name)["']?\s*[:=]\s*(?:bearer\s+|basic\s+)?(?:"[^"]*"|'[^']*'|[^\s,;]+)|(?:bearer|basic)\s+[\w.=/+-]+|(?<![\w.+-])[\w.+-]{1,254}@[\w.-]+\.[a-z]+|(?:sk-|gh[pousr]_|github_pat_|eyJ)[\w.-]{10,}|(?<=://)[^/:\s]+:[^/@\s]+@|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?!\d{4}-\d\d-\d\d)(?:\d[ -]?){10,19}\b"""
)


def redact(value):
    return (
        SECRET.sub("[REDACTED]", str(value).replace("\0", ""))
        if value is not None
        else None
    )


def timestamp(value):
    match = DATE.search(str(value))
    if match:
        try:
            dt = datetime.fromisoformat(match[1].replace(",", "."))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            pass


def parse(value, service):
    obj = value if isinstance(value, dict) else {}

    def get(*keys):
        return next((redact(obj[k]) for k in keys if obj.get(k) is not None), None)

    body = get("message", "msg", "event") or redact(value)
    first, _, stack = body.partition("\n")
    level = LEVEL.search(get("level", "severity", "levelname") or first)
    exc = EXCEPTION.search(body + " " + (get("stack_trace", "stack") or ""))
    thread = re.search(r"\[([^\]]+)\]\s+([\w.$]+)\s*:", first)

    def field(key):
        m = re.search(key + r"[:=]\s*([\w-]+)", first, re.I)
        return m[1] if m else None

    message = first[: cfg.entry_length]
    fingerprint = re.sub(
        r"\b(?:[0-9a-f-]{8,}|\d+)\b", "?", DATE.sub("", message), flags=re.I
    ).strip()[:300]
    return dict(
        timestamp=timestamp(get("timestamp", "time", "@timestamp", "asctime") or first),
        level=level[1].upper().replace("WARNING", "WARN")
        if level
        else ("ERROR" if exc else "INFO"),
        service=get("service", "service_name") or redact(service),
        exception=get("exception_type", "exception") or (exc[1] if exc else None),
        message=message,
        trace_id=get("traceId", "trace_id") or field("trace_?id"),
        correlation_id=get("correlationId", "correlation_id")
        or field("correlation_?id"),
        thread=get("thread", "thread_name") or (thread[1] if thread else None),
        logger=get("logger", "logger_name", "name") or (thread[2] if thread else None),
        stack=(get("stack", "stack_trace", "exc_info") or stack)[: cfg.entry_length],
        fingerprint=fingerprint,
    )


def records(file, ext):
    prefix = file.read(1024).lstrip()
    file.seek(0)
    if ext == ".json" or prefix.startswith(b"[{"):
        yield from ijson.items(file, "item" if prefix.startswith(b"[") else "")
        return
    current = ""
    while raw := file.readline(cfg.entry_length + 1):
        if len(raw) > cfg.entry_length or b"\0" in raw:
            raise ValueError
        line = raw.decode().rstrip()
        if not line:
            continue
        if current and (
            line.startswith((" ", "\t", "Caused by:", "Traceback", "..."))
            or (
                EXCEPTION.match(line) and ("Traceback" in current or "ERROR" in current)
            )
        ):
            current = (current + "\n" + line)[: cfg.entry_length]
            continue
        if current:
            yield current
            current = ""
        if ext == ".jsonl" or line.startswith("{"):
            try:
                yield json.loads(line)
                continue
            except ValueError:
                if ext == ".jsonl":
                    raise
        current = line
    if current:
        yield current


def ingest(c, incident, file, ext):
    start = time.monotonic()
    batch = []
    count = 0

    def flush():
        keys = list(batch[0])
        c.execute(
            text(
                f"INSERT INTO log_entries({','.join(keys)}) VALUES ({','.join(':' + k for k in keys)})"
            ),
            batch,
        )
        batch.clear()

    try:
        for count, value in enumerate(records(file, ext), 1):
            if (
                count > cfg.max_entries
                or time.monotonic() - start > cfg.parse_seconds
                or len(str(value)) > cfg.entry_length
            ):
                raise HTTPException(
                    413, "Record, entry size or parse time limit reached"
                )
            batch.append(
                parse(value, incident["service"]) | {"incident_id": incident["id"]}
            )
            if len(batch) == 500:
                flush()
        if batch:
            flush()
    except (ValueError, ijson.JSONError, RecursionError):
        raise HTTPException(422, "Invalid, binary or oversized log entry")
    if not count:
        raise HTTPException(422, "No log records")
    return {"count": count}


@router.post("/incidents/{id}/logs", status_code=201)
def upload(id: int, file: UploadFile, uid: User):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".log", ".txt", ".json", ".jsonl"):
        raise HTTPException(415, "Unsupported log format")
    if not file.size or file.size > cfg.max_upload:
        raise HTTPException(413, "Empty or oversized upload")
    with engine.begin() as c:
        i = owned(c, uid, "incident", id)
        return ingest(c, i, file.file, ext)


def search(
    c,
    i,
    q="",
    level="",
    exception="",
    start=None,
    end=None,
    limit=50,
    offset=0,
    undated=False,
):
    where = """ FROM log_entries WHERE incident_id=:id AND (:level='' OR level=:level) AND (:exception='' OR exception=:exception)
    AND (:q='' OR message ILIKE :like OR stack ILIKE :like OR trace_id=:q OR correlation_id=:q)"""
    args = dict(
        id=i["id"],
        level=level,
        exception=exception,
        q=q,
        like=f"%{q}%",
        limit=limit,
        offset=offset,
    )
    if undated:
        where += " AND timestamp IS NULL"
    for key, op, value in (("start", ">=", start), ("end", "<=", end)):
        if value:
            where += f" AND timestamp {op} :{key}"
            args[key] = value

    def run(sql):
        return rows(c, sql, **args)

    return {
        "entries": run(
            "SELECT *"
            + where
            + " ORDER BY timestamp DESC NULLS LAST,id DESC LIMIT :limit OFFSET :offset"
        ),
        "groups": run(
            "SELECT exception,fingerprint,count(*) AS count,min(id) AS sample_id"
            + where
            + " AND level IN ('ERROR','FATAL','CRITICAL') GROUP BY exception,fingerprint ORDER BY count DESC,sample_id LIMIT 20"
        ),
        "exceptions": run(
            "SELECT exception,count(*) AS count"
            + where
            + " AND exception IS NOT NULL GROUP BY exception ORDER BY count DESC LIMIT 20"
        ),
        "timeline": run(
            "SELECT date_trunc('minute',timestamp) AS minute,count(*) AS count"
            + where
            + " AND level IN ('ERROR','FATAL','CRITICAL') GROUP BY minute ORDER BY minute LIMIT 120"
        ),
    }


@router.get("/incidents/{id}/logs")
def explore(
    id: int,
    uid: User,
    q: str = "",
    level: str = "",
    exception: str = "",
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    with engine.connect() as c:
        return search(
            c,
            owned(c, uid, "incident", id),
            q,
            level,
            exception,
            start,
            end,
            limit,
            offset,
        )
