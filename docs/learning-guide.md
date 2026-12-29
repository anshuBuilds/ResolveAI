# ResolveAI for a Spring Boot developer

Start with one checkout failure. Trace it from the New investigation form to the persisted report, then follow a citation back to a redacted log. In a debugger, pause at the route, the SQL query, the tool invocation and report validation. At each point identify who owns the data and which fields are trusted.

## 1. HTTP and validation

Read `app/main.py` and `app/resources.py`. A decorator such as `@router.post` plays the role of `@PostMapping`. A Pydantic model combines a DTO and validation annotations. `Literal` restricts choices and `Annotated` carries metadata without changing the underlying type. Dependencies serve some of the roles of Spring argument resolvers and filters.

Keeping request schemas separate prevents accidental persistence of unknown model fields. A hand-written dictionary validator is possible but easily diverges from OpenAPI. In Python, `str | None` permits null and a default makes an argument optional. They are separate concerns. Test a partial PATCH with missing and null values. Practice adding a validated incident label.

## 2. Authentication and isolation

Follow `app/auth.py`. `User` is an annotated dependency that derives the principal from the server session. Compare this to a security context populated by a Spring Security filter. `secrets` generates session material and Argon2 verifies passwords. Cookies allow revocation through one database row. A stateless JWT would need a separate invalidation design.

A logged-in user can still submit another project's ID. Read `owned` and trace the joins. Try the isolation test with a second account and an expired session. Practice implementing a list of active sessions without exposing tokens.

## 3. Transactions and repositories

The engine is comparable to a pooled DataSource. `with engine.begin() as c` scopes a transaction. Normal exit commits and exceptions roll back. Bound placeholders are similar to NamedParameterJdbcTemplate, while Alembic revisions resemble Flyway migrations. SQL is explicit to expose PostgreSQL operators and row locks. An ORM is a reasonable alternative for repetitive entity persistence.

Never compose SQL identifiers from request input. Avoid holding locks during provider calls. Run migrations against a new test database and inspect `EXPLAIN ANALYZE` for an incident timeline. Practice adding an index and measuring whether the planner chooses it.

## 4. Log processing

In `app/logs.py` a generator uses `yield` to produce records lazily, like an iterator over a BufferedReader. `:=` assigns while checking the next line. Regular expression capture groups extract fields. SQL groups fingerprints and chooses representative records. This keeps memory proportional to batches rather than the complete log archive.

A naive split can lose multiline exceptions. A broad redactor can accidentally erase timestamp digits. Test malformed JSONL, timezone offsets, long lines and the last buffered record. Practice adding a parser for a format from a Spring application and writing the fixture first.

## 5. Retrieval

In `app/knowledge.py` read `chunks`, `embed`, `retrieve` and `rrf` in order. A comprehension constructs vectors or dictionaries. `enumerate(rank, 1)` starts ranking at one. `defaultdict(float)` works like using a Java map with a zero default.

Keyword matching handles identifiers. Cosine ranks normalized directions. RRF avoids mixing raw numbers with incompatible scales. The demo encoder only hashes tokens. A trained embedding provider can relate semantically similar phrases. Test document replacement and deliberately change the embedding profile in a disposable project. Practice computing the ranking of two three-item lists on paper, then write a regression test.

## 6. Providers, tools and reports

Read `app/agent.py` beside `app/tools.py` and `app/reports.py`. The registry is a dictionary of names, schemas and purposes. Compare it to a map of strategy beans. `model_validate` parses untrusted values, and `model_dump(mode="json")` produces serializable data. A future with a timeout limits how long the orchestrator waits.

A fixed pipeline is useful for evaluation controls. The agent instead chooses its next request from current observations. Model failures, repeated calls or a forged citation must leave a bounded result. Study the provider doubles in the tests. Practice adding a read-only tool that counts distinct traces and cannot accept a user ID.

## 7. Workers and UI

`app/jobs.py` uses a lifespan context manager to start and stop bounded polling threads. Think of a scheduled Spring executor with persistent job records. `FOR UPDATE SKIP LOCKED` lets another worker claim the next row. A durable external queue would support independent scaling.

React Query caches the resource. An SSE event invalidates a query and the browser retrieves the latest state. A React effect returns a cleanup callback that closes its event source. Disconnect the browser, reload and inspect replay. Practice testing cancellation between two tool calls and explaining the race with final report persistence.

## 8. Evaluation

Read `app/evaluation/run.py` and `metrics.py` as a parameterized JUnit experiment. Dictionaries carry actual observations while separate annotations supply expected behavior after investigation. A generator expression computes per-case values. Missing usage stays null.

A single accuracy score can hide an agent that always guesses. Pair it with abstention, evidence coverage and human review. Run two cases before the full split. Practice designing a misleading-commit case and writing down which evidence should change the conclusion before trying it.
