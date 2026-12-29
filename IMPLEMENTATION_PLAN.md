# ResolveAI delivery
Build a modular monolith. React calls FastAPI under /api/v1, services use SQLAlchemy repositories backed by PostgreSQL. Sessions own projects, projects contain documents and incidents, incidents contain normalized logs and investigations. Each run captures events, tool calls, evidence and a validated report. Human resolutions are separate. Evaluation runs own case results.
1. Establish Compose, migration, authenticated CRUD, CSRF and ownership tests.
2. Upload incident logs, aggregate, queue an investigation and display the persisted report.
3. Index project documents and compare keyword, cosine and reciprocal rank fusion.
4. Use provider-selected, typed read-only tools with bounded execution and durable progress.
5. Run isolated synthetic experiments and expose measured results.
6. Complete the investigation workspace, history, exports and demo flows.
7. Verify with real pgvector, browser tests and clean builds. Document operation, architecture and trade-offs.
Use resource collections for POST and paginated GET, PATCH for edits, /events for replay, /cancel for cancellation and /report for export. Expose OpenAPI as the executable contract. Integrate verified milestones into develop by fast-forward where possible. Push only develop to origin and leave main untouched.
