# ResolveAI

Investigate an application failure from one workspace. Bring the logs, service context and runbooks, inspect the sources behind each claim, then record the diagnosis an engineer actually verified.

![The investigation workspace showing an order timeout, tool timeline and supporting evidence](docs/screenshots/investigation.png)

## Try it locally

Use Docker with Compose v2 and BuildKit. From the repository root on Linux or macOS run

```sh
cp .env.example .env
docker compose up --build
```

On Windows PowerShell use `Copy-Item .env.example .env` followed by `docker compose up --build`. Keep an existing configuration if you already have one. Initial builds need internet access for packages and images. Demo investigations work offline after installation.

Open [ResolveAI](http://localhost:3000), create an account with a password of at least ten characters, and select **New investigation → Order requests stall at checkout**. Open a LOG citation. Compare what it actually says to the diagnosis. Use **Investigation history → Confirm or correct diagnosis** to record the resolution.

To populate the dashboard with four applications and five scenarios, run the following in a second terminal.

```sh
docker compose exec api python -m app.samples
docker compose exec api python -m app.evaluation.run --strategy all --split all
```

The first command prints a randomly generated demo password and rotates it on each invocation. Sign in with that local account to see the seeded runs and evaluation results. For your own account, add `--email your-address` to the evaluation command. The sample scenarios cover connection acquisition, a payment timeout, cache connectivity, a release regression and missing evidence.

![Dashboard with synthetic incidents](docs/screenshots/dashboard.png)

## Architecture

```mermaid
flowchart LR
    UI[React and TanStack Query] -->|JSON, uploads and SSE| API[FastAPI]
    API --> App[Application services]
    App --> DB[(PostgreSQL and pgvector)]
    DB -->|Queued runs| Worker[Bounded workers in API process]
    Worker --> Agent[Agent loop]
    Agent --> Provider[Demo or OpenAI-compatible provider]
    Agent --> Tools[Read-only tools]
    Tools --> DB
    Tools --> GitHub[GitHub REST or fixtures]
    Agent --> Validator[Citation and schema checks]
    Validator --> DB
```

- **Client** uses TypeScript, Vite, Tailwind, an adapted shadcn/ui button, React Router, Recharts, Lucide, React Hook Form, Zod and Sonner.
- **Server** uses Python 3.12, FastAPI, Pydantic v2, SQLAlchemy Core, psycopg, Alembic, HTTPX and the OpenAI SDK. Python and SQL compute statistics and enforce ownership.
- **Investigation** combines typed, read-only tools with durable event replay. Reports separate observed symptoms, hypotheses, alternatives, verification steps, missing data and limitations. Export as Markdown or PDF.
- **Knowledge** supports text PDFs, Markdown and plain text. Compare lexical, vector and fused rankings in the playground. Source snapshots survive document replacement.
- **Interface** exposes [OpenAPI](http://localhost:8100/docs), [health](http://localhost:8100/health) and [readiness](http://localhost:8100/ready). Authenticated writes require the session cookie and the `csrf` cookie value in `X-CSRF-Token`. Use JSON for writes without files, including `{}` for start and cancel.

## Measured offline evaluation

![Strategy comparison from stored experiments](docs/screenshots/evaluations.png)

The v2 suite contains 15 development cases and 21 test cases. These measurements combine both splits. Retrieval averages exclude the two cases with no relevant documents. Results are from one local execution using fixture commits, rule-based diagnosis and hashed word vectors. No paid model was used.

| Strategy | Recall@5 | MRR@5 | P50 ms | P95 ms |
|---|---:|---:|---:|---:|
| Summary only | — | — | 3.84 | 8.16 |
| Keyword | 94.1% | 0.844 | 6.02 | 9.80 |
| Vector | 89.7% | 0.701 | 6.75 | 16.40 |
| Hybrid | 94.1% | 0.838 | 7.95 | 10.37 |
| Agent | 94.1% | 0.858 | 8.47 | 15.42 |

The offline diagnosis rules matched 31 of 36 categories under every strategy. These rules use log signatures, so the comparison cannot establish a diagnostic gain from retrieval. One misleading cache error led to an incorrect diagnosis. Four unfamiliar symptom descriptions caused abstentions. [Evaluation methodology](docs/evaluation.md) explains scoring, live opt-in and review.

## Live configuration and limits

Set `MODE=live`, `OPENAI_BASE_URL`, `OPENAI_API_KEY`, `MODEL`, `EMBEDDING_MODEL` and `DIMENSIONS` in the server environment. The chat provider must support native tools and Chat Completions structured output. For a separate embedding provider, set both `EMBEDDING_BASE_URL` and `EMBEDDING_API_KEY`; leave both blank to use the chat provider. The embedding provider must support embedding dimensions. Recreate the API and reindex documents after changing profiles. Configure GitHub with `owner/repository` on the project. See [security](docs/security.md) before enabling private access.

This MVP uses one API process, best-effort redaction, bounded uploads and exact vector search. Text extraction has no OCR. The built-in PDF font has limited Unicode coverage. Live integrations require independent verification. Priorities for a larger deployment include a durable external worker, stronger data-loss prevention, scalable vector indexing and broader human-graded evaluations.

## Engineering guides

[Local commands, tests and deployment](docs/deployment.md) · [Architecture](docs/architecture.md) · [Database](docs/database-design.md) · [Retrieval](docs/rag-pipeline.md) · [Agent workflow](docs/agent-workflow.md) · [Decisions](docs/engineering-decisions.md) · [Learning guide](docs/learning-guide.md) · [Interview preparation](docs/interview-preparation.md) · [AI usage](docs/AI_USAGE.md) · [Progress](PROGRESS.md)
