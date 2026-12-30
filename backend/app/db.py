from typing import Literal

from fastapi import HTTPException
from pydantic import NonNegativeInt, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import create_engine, text


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    database_url: str = (
        "postgresql+psycopg://resolve:local-development-only@127.0.0.1:55432/resolve"
    )
    mode: Literal["demo", "live"] = "demo"
    environment: Literal["development", "test", "production"] = "development"
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    dimensions: PositiveInt = 1536
    github_token: str = ""
    github_repository: str = ""
    github_owner_id: int = 0
    max_upload: PositiveInt = 25 * 1024**2
    max_entries: PositiveInt = 100000
    entry_length: PositiveInt = 8192
    parse_seconds: PositiveInt = 30
    chunk_size: PositiveInt = 500
    overlap: NonNegativeInt = 75
    top_k: PositiveInt = 5
    iterations: PositiveInt = 8
    max_tools: PositiveInt = 12
    deadline: PositiveInt = 120
    tool_timeout: PositiveInt = 10
    chat_timeout: PositiveInt = 45
    selection_tokens: PositiveInt = 1600
    report_tokens: PositiveInt = 6144
    retries: NonNegativeInt = 1
    tokens: PositiveInt = 32000
    concurrency: PositiveInt = 2
    rate: PositiveInt = 180
    input_price: float = 0
    output_price: float = 0
    embedding_price: float = 0


cfg = Settings()
production = cfg.environment == "production"
if production and (cfg.mode == "demo" or "local-development-only" in cfg.database_url):
    raise RuntimeError(
        "Production requires live mode and a dedicated database credential"
    )
engine = create_engine(
    cfg.database_url,
    pool_pre_ping=True,
    connect_args={"options": "-c statement_timeout=15000"},
)


def query(c, sql, **args):
    return c.execute(text(sql), args)


def rows(c, sql, **args):
    return [dict(r) for r in query(c, sql, **args).mappings()]


def one(c, sql, **args):
    result = query(c, sql, **args).mappings().first()
    if result is None:
        raise HTTPException(404, "Resource not found")
    return dict(result)


def owned(c, uid, kind, id):
    joins = {
        "project": "projects x",
        "incident": "incidents x JOIN projects p ON x.project_id=p.id",
        "document": "documents x JOIN projects p ON x.project_id=p.id",
        "investigation": "investigations x JOIN incidents i ON x.incident_id=i.id JOIN projects p ON i.project_id=p.id",
        "evaluation": "evaluation_runs x",
    }
    alias = "x" if kind in ("project", "evaluation") else "p"
    return one(
        c,
        f"SELECT x.* FROM {joins[kind]} WHERE x.id=:id AND {alias}.user_id=:uid",
        id=id,
        uid=uid,
    )
