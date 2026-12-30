# Development and deployment

Use Node 24, npm, uv, Python 3.12 and a recent Docker Compose v2. The Compose database exposes local port 55432. The API uses 8100 and Nginx uses 3000. Host-only bindings are intentional. The frontend uses relative API URLs. Vite and Nginx proxy the API, preserving cookies and event streams.

## Local containers

Copy the example configuration as described in the README. The default password is disposable development configuration. Use URL-safe database credentials in the interpolated Compose connection string.

```sh
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
docker compose exec api alembic current
docker compose exec api alembic upgrade head
docker compose exec api python -m app.samples
docker compose exec api python -m app.evaluation.run --strategy all --split dev
docker compose exec api python -m app.evaluation.compare
docker compose cp api:/srv/evaluations/reports ./backend/evaluations/
docker compose down
```

The API entry point runs pending Alembic revisions before Uvicorn starts. A migration error blocks readiness. Recreating an API container loses its local CSV/JSON files, while the database volume retains reports and evaluations. Copy exports before recreation. Use `docker compose logs --tail 100 api` to diagnose startup.

For a disposable isolated installation use `docker compose -p resolveai_scratch up --build` with the regular stack stopped. Only after checking the project name and confirming it contains no valuable data, reset that installation with `docker compose -p resolveai_scratch down --volumes`. This destroys that project's database.

## Run the processes independently

Start `docker compose up -d db` from the root. In one shell run the following.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run uvicorn app.main:app --port 8100
```

In a second shell run `cd frontend`, `npm ci` and `npm run dev`. Use the URL printed by Vite. For a custom password set `DATABASE_URL` explicitly in the backend shell. The default local URL matches the example.

## Tests

From the root, create the test database once with `docker compose exec db createdb -U resolve resolve_test`. On Linux/macOS use the following in a dedicated test shell.

```sh
cd backend
export DATABASE_URL=postgresql+psycopg://resolve:local-development-only@127.0.0.1:55432/resolve_test
export MODE=demo
uv sync --locked
uv run alembic upgrade head
uv run ruff check .
uv run ruff format --check .
uv run pytest -q
```

PowerShell uses `$env:DATABASE_URL = 'postgresql+psycopg://resolve:local-development-only@127.0.0.1:55432/resolve_test'` and `$env:MODE = 'demo'`. Run the same uv commands. The test guard rejects names without the `_test` suffix. Keep the application worker off the test database.

For client checks, start the normal Compose stack and use a separate shell.

```sh
cd frontend
npm ci
npm run lint
npm test
npm run build
npm audit --omit=dev --audit-level=high
npx playwright install chromium
npm run e2e
```

Set `CHROMIUM_PATH` to use a system Chromium executable. Set `APP_URL` to change the browser base URL. Browser tests create synthetic users and records in the target demo instance. Avoid pointing them at a shared production deployment.

## Production checklist

- Run with `ENVIRONMENT=production`, live credentials from a secret manager and a dedicated database. Create the vector extension with a migration role, then limit runtime access. The local Compose database user has broader permissions than a production runtime should have.
- Use TLS, secure cookies, same-origin routing, a strict proxy upload limit and per-client request limiting. Keep the API and PostgreSQL ports private. Disable proxy buffering for SSE.
- Use one application instance with one Uvicorn process. Take and restore-test backups before schema changes. Retain the prior image for compatible rollback. Verify `/ready`, registration policy, ownership and one synthetic investigation before routing traffic.
- Monitor 5xx responses, queued job age, partial reports, provider timeouts and usage. Move recovery to leases and a durable worker before scaling replicas. Define deletion, consent and audit policies before processing real data.

## Check a local chat and embedding setup

The root `.env` stays on your machine. Keep it out of Git and do not send its contents to anyone. Configure chat with `OPENAI_BASE_URL`, `OPENAI_API_KEY` and `MODEL`. For a separate OpenAI-compatible embedding service, set both `EMBEDDING_BASE_URL` and `EMBEDDING_API_KEY`. Leave both blank to reuse the chat client settings. Set `EMBEDDING_MODEL` and match `DIMENSIONS` to its output.

The default limits allow 1,600 completion tokens for tool selection (`SELECTION_TOKENS`) and 6,144 for the structured report (`REPORT_TOKENS`). These include any internal tokens counted by the provider. Each chat call has up to `CHAT_TIMEOUT` seconds (45 by default), within the 120-second investigation deadline. Increasing limits may increase costs and reduce how many calls fit in the overall token budget. Check the timeline and report limitations for truncation, timeout or validation failures. A partial report can also mean that the evidence was insufficient. Upload synthetic logs and a relevant runbook before testing retrieval.

Run from the checkout containing your local configuration. This first command checks settings without making a model request. A demo instance intentionally skips the checks and exits with code 2.

```sh
docker compose run --rm --no-deps --build api python -m app.check_models
```

For an opt-in contract check, set `MODE=live` and verify your endpoint and provider pricing first. The next command can incur charges. It uses a synthetic timeout and sends at most one embedding request and two chat requests. It uses no project data and writes no reports. It is separate from the budgeted evaluation suite.

```sh
docker compose run --rm --no-deps api python -m app.check_models --live
```

A passing check requires a finite, nonzero vector of the expected width, a recognized tool call with valid arguments, and a schema-valid report citing the supplied log. The model may decline to call a tool on a particular attempt. Inspect failures by stage. HTTP 401 or 403 suggests credentials or permissions, 404 suggests the endpoint or model ID, and 429 indicates rate or quota limits. For 400 or 422 check support for explicit embedding dimensions, function calling, parallel_tool_calls and strict JSON Schema output. A successful check confirms compatibility on this example only.

The one-off container reads the latest environment. To apply changed settings to the running service, use `docker compose up -d --force-recreate api web`. Reindex existing documents in a separate project when switching from demo vectors to a trained encoder.
