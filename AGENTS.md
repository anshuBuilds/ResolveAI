# ResolveAI conventions
Read IMPLEMENTATION_PLAN.md and PROGRESS.md before resuming. Use scoped branches and Conventional Commits. Review staged diffs and keep changes local unless authorized. Preserve unrelated changes. Never commit real incidents, credentials, build output or fabricated scores.
Use Python 3.12, uv, npm, PostgreSQL with pgvector and explicit Alembic migrations. Keep API handlers small. Bind SQL parameters and scope every lookup by trusted identity. Treat model and tool output as untrusted. Do not store private reasoning. Use deterministic providers in tests. Keep evaluation labels isolated from prompts.
Run relevant tests after each milestone, update progress and document limitations. Never enable live evaluations by default.
