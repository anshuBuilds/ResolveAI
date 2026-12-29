import json
import logging
import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from . import auth, jobs, knowledge, logs, resources, samples
from .db import cfg, engine, one
from .evaluation import api as evaluations

app = FastAPI(title="ResolveAI", version="1.0", lifespan=jobs.lifespan)
for api in (evaluations, samples, knowledge, auth, resources, logs, jobs):
    app.include_router(api.router, prefix="/api/v1")

counts = defaultdict(deque)


@app.middleware("http")
async def guard(request: Request, call_next):
    start = time.monotonic()
    path = request.url.path
    if request.method not in ("GET", "HEAD", "DELETE"):
        if request.headers.get("sec-fetch-site") == "cross-site" or (
            "multipart/form-data" not in request.headers.get("content-type", "")
            and not request.headers.get("content-type", "").startswith(
                "application/json"
            )
        ):
            return JSONResponse(
                {"detail": "Same-origin JSON or multipart required"}, 403
            )
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > cfg.max_upload + 65536:
            return JSONResponse({"detail": "Missing size or upload too large"}, 413)
    bucket = counts[
        (
            request.client.host if request.client else "",
            path.startswith("/api/v1/auth/l"),
        )
    ]
    while bucket and bucket[0] < start - 60:
        bucket.popleft()
    if len(bucket) >= (20 if path.endswith("/login") else cfg.rate):
        return JSONResponse({"detail": "Rate limited"}, 429)
    bucket.append(start)
    try:
        response = await call_next(request)
    except Exception as exc:
        logging.error(json.dumps({"event": "error", "type": type(exc).__name__}))
        return JSONResponse({"detail": "Request failed"}, 500)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    logging.getLogger("uvicorn.error").info(
        json.dumps(
            {
                "route": getattr(request.scope.get("route"), "path", "unknown"),
                "status": response.status_code,
                "ms": round((time.monotonic() - start) * 1000),
            }
        )
    )
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse(
        {"detail": "Invalid " + ", ".join(str(e["loc"][-1]) for e in exc.errors())}, 422
    )


@app.exception_handler(IntegrityError)
async def duplicate(request, exc):
    return JSONResponse({"detail": "Duplicate or conflicting record"}, 409)


@app.get("/health")
def health():
    return {"status": "ok", "mode": cfg.mode}


@app.get("/ready")
def ready():
    with engine.connect() as c:
        return one(
            c,
            "SELECT version_num AS migration, (SELECT extversion FROM pg_extension WHERE extname='vector') AS vector FROM alembic_version",
        )
