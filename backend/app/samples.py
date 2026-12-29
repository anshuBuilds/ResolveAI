import io
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .auth import User, hasher
from .db import cfg, engine, one, production, query, rows
from .knowledge import store
from .logs import ingest
from .resources import insert

router = APIRouter(tags=["Samples"])
ROOT = Path(__file__).resolve().parents[1] / "evaluations"
cases = json.loads((ROOT / "cases.json").read_text())
books = json.loads((ROOT / "runbooks.json").read_text())
apps = [
    ("Order Service", "Java", "orders"),
    ("Payment Service", "Python", "payments"),
    ("Inventory Service", "Go", "inventory"),
    ("Identity Service", "TypeScript", "identity"),
]
DEMO_EMAIL = "demo@example.org"


def provision(uid, index, mode="demo", measure=None, full=False):
    name, language, service = apps[index]
    with engine.begin() as c:
        query(c, "SELECT id FROM users WHERE id=:id FOR UPDATE", id=uid)
        existing = rows(
            c,
            "SELECT id FROM projects WHERE user_id=:u AND name=:n",
            u=uid,
            n="Sample · " + name,
        )
        if existing:
            return existing[0]["id"]
        p = insert(
            c,
            "projects",
            dict(
                user_id=uid,
                name="Sample · " + name,
                language=language,
                environment="production",
                repository="example/" + service,
            ),
        )
        time = datetime.now(UTC) - timedelta(days=45)
        previous = insert(
            c,
            "incidents",
            dict(
                title="Intermittent request delays",
                description="Requests stalled during peak traffic",
                service=service,
                project_id=p["id"],
                environment="production",
                severity="Medium",
                occurred_at=time,
                window_minutes=30,
                status="Resolved",
            ),
        )
        insert(
            c,
            "confirmed_resolutions",
            dict(
                incident_id=previous["id"],
                diagnosis="Worker saturation during a scheduled import",
                resolution="Moved batch import to quieter hours and verified request latency",
                confirmed_at=time + timedelta(hours=1),
            ),
        )
    for key, body in books.items():
        if full or key in ("R04", "R08", "R11", "R10", "R13", "R01"):
            store(uid, p["id"], key + ".md", body.encode(), mode=mode, metrics=measure)
    return p["id"]


def load_case(uid, case, pid, days=0):
    now = (datetime.now(UTC) - timedelta(days=days)).replace(microsecond=0)
    service = apps[case["app"]][2]
    with engine.begin() as c:
        i = insert(
            c,
            "incidents",
            dict(
                project_id=pid,
                service=service,
                title=case["title"],
                description=case["description"],
                severity=case["severity"],
                environment="production",
                occurred_at=now,
                window_minutes=30,
            ),
        )
        data = []
        for idx, (level, message) in enumerate(case["logs"]):
            data.append(
                json.dumps(
                    dict(
                        timestamp=(now - timedelta(seconds=60 * idx)).isoformat(),
                        service=service,
                        trace_id="req-" + str(idx + 101),
                        level=level,
                        message=message,
                    )
                )
            )
        ingest(c, i, io.BytesIO("\n".join(data).encode()), ".jsonl")
        return i


def demo_only():
    if cfg.mode != "demo" or production:
        raise HTTPException(404)


@router.get("/samples")
def samples(uid: User):
    demo_only()
    return [{"id": r["id"], "title": r["title"]} for r in cases if r.get("sample")]


@router.post("/samples/{case_id}", status_code=201)
def sample(case_id: str, uid: User):
    demo_only()
    case = next((r for r in cases if r["id"] == case_id and r.get("sample")), None)
    if case is None:
        raise HTTPException(404)
    return load_case(uid, case, provision(uid, case["app"]))


def seed():
    import secrets

    demo_only()
    password = secrets.token_urlsafe(15)
    with engine.begin() as c:
        uid = one(
            c,
            "INSERT INTO users(email,password_hash) VALUES(:e,:h) ON CONFLICT(email) DO UPDATE SET password_hash=excluded.password_hash RETURNING id",
            e=DEMO_EMAIL,
            h=hasher.hash(password),
        )["id"]
        query(c, "DELETE FROM sessions WHERE user_id=:u", u=uid)
    print("Local demo login (password rotated)", DEMO_EMAIL, password)
    from .jobs import start

    for n, case in enumerate(r for r in cases if r.get("sample")):
        pid = provision(uid, case["app"])
        with engine.connect() as c:
            if rows(
                c,
                "SELECT id FROM incidents WHERE project_id=:p AND title=:t",
                p=pid,
                t=case["title"],
            ):
                continue
        i = load_case(uid, case, pid, days=n)
        start(i["id"], uid, case["id"])


if __name__ == "__main__":
    seed()
