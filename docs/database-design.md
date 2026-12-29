# Database design

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : authenticates
    USERS ||--o{ PROJECTS : owns
    PROJECTS ||--o{ INCIDENTS : groups
    PROJECTS ||--o{ DOCUMENTS : contains
    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : indexes
    INCIDENTS ||--o{ LOG_ENTRIES : records
    INCIDENTS ||--o| CONFIRMED_RESOLUTIONS : confirms
    INCIDENTS ||--o{ INVESTIGATIONS : investigates
    INVESTIGATIONS ||--o{ TOOL_EXECUTIONS : records
    INVESTIGATIONS ||--o{ INVESTIGATION_EVENTS : emits
    INVESTIGATIONS ||--o{ EVIDENCE : captures
    INVESTIGATIONS ||--o| INVESTIGATION_REPORTS : produces
    USERS ||--o{ EVALUATION_RUNS : owns
    EVALUATION_RUNS ||--o{ EVALUATION_CASE_RESULTS : measures
```

Integer IDs narrow foreign keys. Parent ownership comes from joins, never a model-supplied tenant field. Evidence has a composite key of investigation and source code. A citation must resolve within that run. A resolution has a unique incident key. Every repeated investigation preserves its own report.

Five Alembic revisions create the core, logs, run state, documents and evaluation tables. A partial unique index permits one queued/running investigation per incident. The optional Idempotency-Key is unique per incident. Timestamp and severity indexes match the log explorer. GIN indexes document terms. JSONB stores variable tool outputs, evidence snapshots, reports and metric dictionaries. The database uses time-zone-aware timestamps. Offset pagination is simple but can move under concurrent inserts.

The vector column accepts different dimensions across projects. Model and dimension checks precede cosine retrieval. Reindex the entire project when changing profiles. Exact search is adequate for these fixtures. Consider partitioned or partial HNSW indexes for a fixed embedding profile when measured scan latency exceeds the target. Measure filtered recall, index build time and memory before migrating.
