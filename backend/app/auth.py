import hashlib
import secrets
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr, Field

from .db import cfg, engine, one, production, query, rows

router = APIRouter(prefix="/auth", tags=["Account"])
hasher = PasswordHasher()


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def identify(request: Request):
    with engine.connect() as c:
        found = rows(
            c,
            "SELECT user_id,csrf FROM sessions WHERE token=:t AND expires>now()",
            t=digest(request.cookies.get("session", "")),
        )
    if not found:
        raise HTTPException(401, "Sign in required")
    if request.method != "GET" and not secrets.compare_digest(
        found[0]["csrf"], request.headers.get("x-csrf-token", "")
    ):
        raise HTTPException(403, "Invalid CSRF token")
    return found[0]["user_id"]


User = Annotated[int, Depends(identify)]


def session(c, response, uid, email):
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    query(c, "DELETE FROM sessions WHERE expires<=now()")
    query(
        c,
        "INSERT INTO sessions VALUES (:t,:u,:csrf,now()+interval '12 hours')",
        t=digest(token),
        u=uid,
        csrf=csrf,
    )
    for key, value in [("session", token), ("csrf", csrf)]:
        response.set_cookie(
            key,
            value,
            httponly=key == "session",
            samesite="strict",
            secure=production,
            max_age=43200,
        )
    return dict(id=uid, email=email, mode=cfg.mode)


@router.post("/register", status_code=201)
def register(data: Credentials, response: Response):
    with engine.begin() as c:
        email = data.email.lower()
        if cfg.mode == "demo" and email == "demo@example.org":
            raise HTTPException(409, "Reserved for local seeding")
        uid = one(
            c,
            "INSERT INTO users(email,password_hash) VALUES (:e,:h) RETURNING id",
            e=email,
            h=hasher.hash(data.password),
        )["id"]
        return session(c, response, uid, email)


@router.post("/login")
def login(data: Credentials, response: Response):
    with engine.begin() as c:
        result = rows(c, "SELECT * FROM users WHERE email=:e", e=data.email.lower())
        try:
            if result and hasher.verify(result[0]["password_hash"], data.password):
                return session(c, response, result[0]["id"], result[0]["email"])
        except VerifyMismatchError:
            pass
        raise HTTPException(401, "Invalid credentials")


@router.get("/me")
def me(uid: User):
    with engine.connect() as c:
        return one(c, "SELECT id,email FROM users WHERE id=:u", u=uid) | {
            "mode": cfg.mode
        }


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, uid: User):
    with engine.begin() as c:
        query(
            c,
            "DELETE FROM sessions WHERE token=:t",
            t=digest(request.cookies["session"]),
        )
    for key in ("session", "csrf"):
        response.delete_cookie(key)
