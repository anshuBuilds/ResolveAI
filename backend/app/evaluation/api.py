from fastapi import APIRouter

from ..auth import User
from ..db import engine, owned, rows
from ..resources import Limit, Offset

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


@router.get("")
def history(uid: User, limit: Limit = 50, offset: Offset = 0):
    with engine.connect() as c:
        return rows(
            c,
            "SELECT * FROM evaluation_runs WHERE user_id=:u ORDER BY id DESC LIMIT :l OFFSET :o",
            u=uid,
            l=limit,
            o=offset,
        )


@router.get("/{id}")
def evaluation(id: int, uid: User):
    with engine.connect() as c:
        return owned(c, uid, "evaluation", id)


@router.get("/{id}/cases")
def results(id: int, uid: User, limit: Limit = 50, offset: Offset = 0):
    with engine.connect() as c:
        owned(c, uid, "evaluation", id)
        return [
            r["result"]
            for r in rows(
                c,
                "SELECT result FROM evaluation_case_results WHERE run_id=:id ORDER BY case_id LIMIT :l OFFSET :o",
                id=id,
                l=limit,
                o=offset,
            )
        ]
