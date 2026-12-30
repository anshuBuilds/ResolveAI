import hashlib
import io
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, UploadFile
from openai import OpenAI
from pydantic import Field
from pypdf import PdfReader

from .auth import User
from .db import cfg, engine, one, owned, query, rows
from .logs import redact
from .reports import provider
from .resources import Limit, Offset, Strict

router = APIRouter(tags=["Knowledge"])


def embedding_provider(timeout):
    if not cfg.embedding_api_key and not cfg.embedding_base_url:
        return provider(timeout)
    if not cfg.embedding_api_key or not cfg.embedding_base_url:
        raise ValueError("Set both EMBEDDING_API_KEY and EMBEDDING_BASE_URL")
    return OpenAI(
        api_key=cfg.embedding_api_key,
        base_url=cfg.embedding_base_url,
        timeout=timeout,
        max_retries=0,
    )


def profile(mode):
    return (
        ("hash-bow-v1", 384)
        if mode == "demo"
        else (cfg.embedding_model, cfg.dimensions)
    )


def tokens(value):
    return re.findall(r"[\w-]+", value.casefold())


def embed(texts, mode, metrics=None):
    model, dims = profile(mode)
    if mode == "demo":
        vectors = []
        for text in texts:
            v = [0] * dims
            for word in tokens(text):
                pos = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4]) % dims
                v[pos] += 1
            length = math.sqrt(sum(x * x for x in v))
            if not length:
                raise ValueError("Empty embedding")
            vectors.append([n / length for n in v])
        return vectors
    result = embedding_provider(cfg.tool_timeout).embeddings.create(
        input=texts, model=model, dimensions=dims
    )
    if metrics is not None and not result.usage:
        metrics["missing_usage"] = True
    if metrics is not None and result.usage:
        metrics["embeddings"] = metrics.get("embeddings", 0) + result.usage.total_tokens
    if len(result.data) != len(texts) or any(
        len(r.embedding) != dims for r in result.data
    ):
        raise ValueError("Embedding profile mismatch")
    return [r.embedding for r in result.data]


def chunks(pages):
    # Approximate tokens using character counts, preserve paragraph boundaries.
    size = cfg.chunk_size * 4
    overlap = min(cfg.overlap * 4, size // 2)
    for page, text in pages:
        heading = ""
        buffer = ""
        for paragraph in re.split(
            r"\n\s*\n|(?=^#{1,6} )", text.replace("\r", ""), flags=re.M
        ):
            paragraph = paragraph.strip()
            if not paragraph:
                continue
            new_section = paragraph.startswith("#")
            if buffer and (new_section or len(buffer) + len(paragraph) + 2 > size):
                yield page, heading, buffer
                buffer = "" if new_section or not overlap else buffer[-overlap:]
            if new_section:
                heading = paragraph.splitlines()[0].strip("# ")[:200]
            buffer = (buffer + "\n\n" + paragraph).strip()
            while len(buffer) > size:
                cut = buffer.rfind(" ", size * 3 // 4, size)
                cut = size if cut < 0 else cut
                yield page, heading, buffer[:cut]
                buffer = buffer[cut - overlap :]
        if buffer:
            yield page, heading, buffer


def prepare(raw, name, mode, metrics=None):
    if name.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > 200 or reader.is_encrypted:
            raise ValueError
        pages = ((n, redact(p.extract_text())) for n, p in enumerate(reader.pages, 1))
    else:
        if b"\0" in raw:
            raise ValueError
        pages = [(None, redact(raw.decode("utf-8-sig")))]
    items = []
    for page, h, body in chunks(pages):
        if tokens(body):
            items.append(dict(page=page, heading=h, body=body, idx=len(items)))
        if len(items) > 500:
            raise ValueError
    if not items:
        raise ValueError
    for i in range(0, len(items), 32):
        batch = items[i : i + 32]
        for item, v in zip(
            batch, embed([r["body"] for r in batch], mode, metrics), strict=True
        ):
            item["v"] = json.dumps(v)
    return items


def save_chunks(c, id, items):
    query(c, "DELETE FROM document_chunks WHERE document_id=:id", id=id)
    for item in items:
        query(
            c,
            "INSERT INTO document_chunks(document_id,idx,page,heading,body,embedding) VALUES(:id,:idx,:page,:heading,:body,cast(:v as vector))",
            id=id,
            **item,
        )
    return one(c, "UPDATE documents SET status='ready' WHERE id=:id RETURNING *", id=id)


def store(uid, pid, name, raw, replace=None, mode=None, metrics=None):
    mode = mode or cfg.mode
    model, dims = profile(mode)
    if Path(name).suffix.lower() not in (".txt", ".md", ".pdf") or len(name) > 200:
        raise HTTPException(415, "Provide Markdown, text or PDF")
    with engine.begin() as c:
        owned(c, uid, "project", pid)
        args = dict(
            p=pid,
            n=redact(Path(name).name),
            h=hashlib.sha256(raw).hexdigest(),
            m=model,
            d=dims,
        )
        if replace:
            if owned(c, uid, "document", replace)["project_id"] != pid:
                raise HTTPException(404)
            id = replace
        else:
            id = one(
                c,
                "INSERT INTO documents(project_id,name,content_hash,model,dimensions) VALUES(:p,:n,:h,:m,:d) RETURNING id",
                **args,
            )["id"]
    try:
        items = prepare(raw, name, mode, metrics)
    except Exception:
        if not replace:
            with engine.begin() as c:
                query(c, "UPDATE documents SET status='failed' WHERE id=:id", id=id)
        raise HTTPException(
            422,
            "Could not extract or embed document. Check file and provider settings.",
        )
    with engine.begin() as c:
        owned(c, uid, "document", id)
        if replace:
            query(
                c,
                "UPDATE documents SET version=version+1,name=:n,content_hash=:h,model=:m,dimensions=:d WHERE id=:id",
                id=id,
                **args,
            )
        return save_chunks(c, id, items)


def rrf(*ranks):
    scores = defaultdict(float)
    items = {}
    for rank in ranks:
        for n, r in enumerate(rank, 1):
            items[r["id"]] = r
            scores[r["id"]] += 1 / (60 + n)
    return [items[i] for i in sorted(scores, key=lambda i: (-scores[i], i))]


def retrieve(c, uid, pid, q, strategy="hybrid", k=None, mode=None, metrics=None):
    owned(c, uid, "project", pid)
    mode = mode or cfg.mode
    model, dims = profile(mode)
    k = k or cfg.top_k
    sql = """SELECT b.id,b.document_id,b.body AS text,b.page,b.heading,b.idx,d.name,d.version,d.model,d.content_hash,d.project_id
    FROM document_chunks b JOIN documents d ON b.document_id=d.id WHERE d.project_id=:p AND d.status='ready'"""
    args = dict(p=pid, l=k * 4, q=q)
    keyword = []
    vector = []
    if strategy != "vector":
        terms = " | ".join(dict.fromkeys(tokens(q)[:40]))
        keyword = rows(
            c,
            sql
            + """ AND (b.terms @@ to_tsquery('simple',:terms) OR strpos(lower(b.body),lower(:q))>0)
        ORDER BY (strpos(lower(b.body),lower(:q))>0) DESC, ts_rank_cd(b.terms,to_tsquery('simple',:terms)) DESC,b.id LIMIT :l""",
            terms=terms,
            **args,
        )
    if strategy != "keyword":
        if rows(
            c,
            "SELECT id FROM documents WHERE project_id=:p AND status='ready' AND (model<>:m OR dimensions<>:d) LIMIT 1",
            p=pid,
            m=model,
            d=dims,
        ):
            raise HTTPException(
                409, "Reindex documents with the current embedding profile"
            )
        v = embed([q], mode, metrics)[0]
        vector = rows(
            c,
            sql
            + " AND d.model=:m AND d.dimensions=:d ORDER BY b.embedding <=> cast(:v as vector),b.id LIMIT :l",
            m=model,
            d=dims,
            v=json.dumps(v),
            **args,
        )
    results = []
    seen = set()
    for r in rrf(keyword, vector):
        if r["text"] not in seen:
            results.append(r)
            seen.add(r["text"])
        if len(results) >= k:
            break
    return results


class Search(Strict):
    query: str = Field(min_length=1, max_length=600, pattern=r"\w")
    strategy: Literal["keyword", "vector", "hybrid"] = "hybrid"
    k: int = Field(default=cfg.top_k, ge=1, le=20)


@router.post("/projects/{id}/knowledge/search")
def playground(id: int, data: Search, uid: User):
    with engine.connect() as c:
        return retrieve(c, uid, id, redact(data.query), data.strategy, data.k)


@router.get("/projects/{id}/documents")
def documents(id: int, uid: User, limit: Limit = 100, offset: Offset = 0):
    with engine.connect() as c:
        owned(c, uid, "project", id)
        return rows(
            c,
            "SELECT d.*,count(b.id) AS chunks FROM documents d LEFT JOIN document_chunks b ON b.document_id=d.id WHERE project_id=:id GROUP BY d.id ORDER BY id DESC LIMIT :l OFFSET :o",
            id=id,
            l=limit,
            o=offset,
        )


def upload_data(file):
    if not file.size or file.size > min(cfg.max_upload, 8 * 1024**2):
        raise HTTPException(413, "Empty or oversized document")
    return file.file.read()


@router.post("/projects/{id}/documents", status_code=201)
def upload(id: int, file: UploadFile, uid: User):
    return store(uid, id, file.filename or "", upload_data(file))


@router.put("/documents/{id}")
def replace(id: int, file: UploadFile, uid: User):
    with engine.connect() as c:
        doc = owned(c, uid, "document", id)
    return store(uid, doc["project_id"], file.filename or "", upload_data(file), id)


@router.get("/documents/{id}")
def preview(id: int, uid: User):
    with engine.connect() as c:
        owned(c, uid, "document", id)
        return rows(
            c,
            "SELECT body,page,heading,idx FROM document_chunks WHERE document_id=:id ORDER BY idx LIMIT 20",
            id=id,
        )


@router.delete("/documents/{id}", status_code=204)
def remove(id: int, uid: User):
    with engine.begin() as c:
        owned(c, uid, "document", id)
        query(c, "DELETE FROM documents WHERE id=:id", id=id)
