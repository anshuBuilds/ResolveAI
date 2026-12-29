from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from .auth import User
from .db import engine, one, owned, query, rows

router = APIRouter(tags=["Workspace"])
Name = Annotated[str, Field(min_length=1, max_length=120)]
Repo = Annotated[
    str, Field(pattern=r"^[a-zA-Z0-9_-]+/[a-zA-Z0-9_-][a-zA-Z0-9._-]*$", max_length=180)
]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Project(Strict):
    name: Name
    language: Name
    environment: Name
    repository: Repo | None = None
    archived: bool = False


class EditProject(Strict):
    name: Name | None = None
    language: Name | None = None
    environment: Name | None = None
    repository: Repo | None = None
    archived: bool | None = None


class Incident(Strict):
    project_id: int
    title: Name
    description: str = Field(min_length=1, max_length=5000)
    environment: Name
    severity: Literal["Critical", "High", "Medium", "Low"]
    service: Name
    occurred_at: AwareDatetime = Field(default_factory=lambda: datetime.now(UTC))
    window_minutes: int = Field(default=60, ge=1, le=43200)
    repository: Repo | None = None


class EditIncident(Strict):
    title: Name | None = None
    description: str | None = Field(None, min_length=1, max_length=5000)
    severity: Literal["Critical", "High", "Medium", "Low"] | None = None
    service: Name | None = None
    environment: Name | None = None
    window_minutes: int | None = Field(None, ge=1, le=43200)
    occurred_at: AwareDatetime | None = None
    repository: Repo | None = None


class Resolution(Strict):
    diagnosis: str = Field(min_length=1, max_length=2000)
    resolution: str = Field(min_length=1, max_length=5000)


def insert(c, table, fields):
    # Keys come only from validated models or internal dictionaries.
    return one(
        c,
        f"INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join(':' + k for k in fields)}) RETURNING *",
        **fields,
    )


def edit(c, table, id, data):
    fields = {
        k: v
        for k, v in data.model_dump(exclude_unset=True).items()
        if v is not None or k == "repository"
    }
    if not fields:
        raise HTTPException(422, "Supply a field to update")
    parts = ",".join(f"{k}=:{k}" for k in fields)
    return one(
        c, f"UPDATE {table} SET {parts} WHERE id=:id RETURNING *", id=id, **fields
    )


@router.post("/projects", status_code=201)
def create_project(data: Project, uid: User):
    with engine.begin() as c:
        return insert(c, "projects", data.model_dump() | {"user_id": uid})


@router.get("/projects")
def projects(uid: User, limit: Limit = 100, offset: Offset = 0):
    with engine.connect() as c:
        return rows(
            c,
            "SELECT * FROM projects WHERE user_id=:u ORDER BY id LIMIT :l OFFSET :o",
            u=uid,
            l=limit,
            o=offset,
        )


@router.get("/projects/{id}")
def project(id: int, uid: User):
    with engine.connect() as c:
        return owned(c, uid, "project", id)


@router.patch("/projects/{id}")
def update_project(id: int, data: EditProject, uid: User):
    with engine.begin() as c:
        owned(c, uid, "project", id)
        return edit(c, "projects", id, data)


@router.post("/incidents", status_code=201)
def create_incident(data: Incident, uid: User):
    with engine.begin() as c:
        if owned(c, uid, "project", data.project_id)["archived"]:
            raise HTTPException(409, "Project archived")
        return insert(c, "incidents", data.model_dump())


@router.get("/incidents")
def incidents(
    uid: User,
    project_id: int | None = None,
    q: str = "",
    status: str = "",
    severity: str = "",
    limit: Limit = 50,
    offset: Offset = 0,
):
    with engine.connect() as c:
        return rows(
            c,
            """SELECT i.*,p.name AS project,r.diagnosis,r.resolution,
        (SELECT id FROM investigations WHERE incident_id=i.id ORDER BY id DESC LIMIT 1) AS run_id
        FROM incidents i JOIN projects p ON p.id=i.project_id LEFT JOIN confirmed_resolutions r ON r.incident_id=i.id
        WHERE p.user_id=:u AND (:p=0 OR p.id=:p) AND (i.title ILIKE :q OR i.service ILIKE :q)
        AND (:s='' OR i.status=:s) AND (:v='' OR i.severity=:v) ORDER BY i.id DESC LIMIT :l OFFSET :o""",
            u=uid,
            p=project_id or 0,
            q=f"%{q}%",
            s=status,
            v=severity,
            l=limit,
            o=offset,
        )


@router.get("/incidents/{id}")
def incident(id: int, uid: User):
    with engine.connect() as c:
        item = owned(c, uid, "incident", id)
        return item | {
            "confirmed": next(
                iter(
                    rows(
                        c,
                        "SELECT * FROM confirmed_resolutions WHERE incident_id=:id",
                        id=id,
                    )
                ),
                None,
            )
        }


@router.patch("/incidents/{id}")
def update_incident(id: int, data: EditIncident, uid: User):
    with engine.begin() as c:
        if owned(c, uid, "incident", id)["status"] != "Open":
            raise HTTPException(409, "Only open incidents can be edited")
        return edit(c, "incidents", id, data)


@router.post("/incidents/{id}/resolve")
def resolve(id: int, data: Resolution, uid: User):
    with engine.begin() as c:
        owned(c, uid, "incident", id)
        if not query(
            c,
            "UPDATE incidents SET status='Resolved' WHERE id=:id AND status IN ('Open','Investigated')",
            id=id,
        ).rowcount:
            raise HTTPException(409, "Incident must be open or investigated")
        return insert(
            c, "confirmed_resolutions", data.model_dump() | {"incident_id": id}
        )


@router.get("/dashboard")
def dashboard(uid: User):
    incident_scope = (
        " FROM incidents i JOIN projects p ON p.id=i.project_id WHERE p.user_id=:u"
    )
    run_scope = " FROM investigations r JOIN incidents i ON i.id=r.incident_id JOIN projects p ON p.id=i.project_id WHERE p.user_id=:u"
    with engine.connect() as c:
        return dict(
            **one(
                c,
                "SELECT count(*) AS total,count(*) FILTER(WHERE i.status='Open') AS open"
                + incident_scope,
                u=uid,
            ),
            **one(
                c,
                "SELECT count(*) AS completed,avg(extract(epoch FROM r.finished_at-r.started_at)) AS duration"
                + run_scope
                + " AND r.status IN ('completed','partial')",
                u=uid,
            ),
            severity=rows(
                c,
                "SELECT i.severity AS name,count(*) AS value"
                + incident_scope
                + " GROUP BY i.severity ORDER BY value DESC",
                u=uid,
            ),
            services=rows(
                c,
                "SELECT i.service AS name,count(*) AS value"
                + incident_scope
                + " GROUP BY i.service ORDER BY value DESC LIMIT 5",
                u=uid,
            ),
            trend=rows(
                c,
                """WITH counts AS (SELECT date(i.occurred_at) AS day,count(*) AS total"""
                + incident_scope
                + """ GROUP BY day)
            SELECT to_char(current_date-n,'Mon DD') AS day,coalesce(total,0) AS total FROM generate_series(13,0,-1) AS n LEFT JOIN counts ON day=current_date-n ORDER BY n DESC""",
                u=uid,
            ),
            recent=rows(
                c,
                "SELECT i.title,i.service,i.severity,r.status,r.created_at,r.id"
                + run_scope
                + " ORDER BY r.id DESC LIMIT 6",
                u=uid,
            ),
        )


@router.get("/investigations")
def history(
    uid: User,
    project_id: int = 0,
    q: str = "",
    severity: str = "",
    status: str = "",
    limit: Limit = 20,
    offset: Offset = 0,
):
    with engine.connect() as c:
        return rows(
            c,
            """SELECT i.*,r.id AS run_id,r.status AS run_status,r.created_at AS investigated_at,d.diagnosis,d.resolution
        FROM incidents i JOIN projects p ON p.id=i.project_id LEFT JOIN investigations r ON r.incident_id=i.id
        LEFT JOIN confirmed_resolutions d ON d.incident_id=i.id WHERE p.user_id=:uid AND (:p=0 OR p.id=:p)
        AND (i.title ILIKE :q OR i.service ILIKE :q) AND (:s='' OR i.severity=:s) AND (:status='' OR i.status=:status)
        ORDER BY coalesce(r.created_at,i.created_at) DESC,i.id DESC LIMIT :limit OFFSET :offset""",
            uid=uid,
            p=project_id,
            q=f"%{q}%",
            s=severity,
            status=status,
            limit=limit,
            offset=offset,
        )
