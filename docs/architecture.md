# Architecture

FastAPI mounts feature routers under `/api/v1`. Pydantic validates input. Session authentication runs as a dependency. SQLAlchemy Core provides pooled transactions, bound parameters and row mappings. The small repository layer in `app/db.py` centralizes ownership joins. Feature-specific queries stay near their service logic.

```mermaid
sequenceDiagram
    actor Engineer
    participant UI as React
    participant API as FastAPI
    participant DB as PostgreSQL
    participant W as Job worker
    participant M as Provider
    Engineer->>UI: Describe an incident
    UI->>API: Create incident and upload files
    API->>DB: Commit normalized, redacted rows
    UI->>API: Start investigation
    API->>DB: Lock incident and enqueue once
    API-->>UI: 202 and run ID
    W->>DB: Claim queued job with SKIP LOCKED
    loop Within bounds
        W->>M: Incident and compact observations
        M-->>W: Tool request or finish
        W->>DB: Authorize read and persist evidence and event
        UI->>API: SSE replay or refresh
    end
    W->>DB: Validate citations and save report
    Engineer->>API: Confirm or correct resolution
```

An upload is a separate transaction from incident creation. If parsing fails, the incident remains available and the malformed upload rolls back. Upload a corrected file in Log explorer and start from history. Document replacement extracts and embeds the new version before swapping chunks in a transaction. A failed replacement preserves prior content.

Polling and worker concurrency favor inspectable behavior at small scale. Jobs survive process restarts in PostgreSQL. Queued work resumes, interrupted running work becomes failed, and interrupted ingestion is marked failed. The trade-off is a single API process and no automatic continuation of an incomplete provider conversation. The job boundary is `process()` and `execute()`. A queue adapter can replace the polling driver.
