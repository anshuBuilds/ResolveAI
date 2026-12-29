# Interview preparation

Use these questions to demonstrate the code and explain a failure mode, rather than memorizing a script.

## Python and HTTP

1. **Why Python for this project?** FastAPI, Pydantic and the provider SDK share type definitions. The database still handles grouping, filtering and ranking.
2. **What does a generator buy in the parser?** Each yield returns one record while retaining parser state. A stack trace can accumulate until the next entry without retaining the whole file.
3. **What does a context manager guarantee?** It runs cleanup on exit. SQLAlchemy commits a successful transaction and rolls it back on an escaping exception.
4. **What is the role of Annotated?** It keeps the base type visible to static tooling while carrying validation or dependency metadata for FastAPI.
5. **How does a PATCH distinguish absent from null?** Pydantic tracks supplied fields. The edit helper uses exclude_unset and permits clearing the optional repository.
6. **Why use synchronous route functions?** The database driver and the service helpers are synchronous. FastAPI dispatches regular route functions to its thread pool. Blocking the async event loop would delay other requests.
7. **Why does start return 202?** The job has been accepted durably. The browser must inspect the run for the eventual outcome.
8. **Which errors are safe to expose?** Return a useful validation, ownership or conflict message. Keep provider exceptions, raw request bodies and SQL details out of responses.

## Persistence and data security

9. **What prevents duplicate active investigations?** An incident row lock serializes starts and a partial unique index enforces one queued or running row. A request key also makes retries reusable after completion.
10. **How is a job claimed?** Select the oldest available queued row with FOR UPDATE SKIP LOCKED, change its state, commit and perform the longer work outside the lock.
11. **Why separate resolutions from reports?** A generated cause is a hypothesis. Only an explicit engineer confirmation supplies historical knowledge to later runs.
12. **What happens if parsing fails halfway through a file?** Batch inserts share the upload transaction. The error rolls them back and leaves the incident available for another upload.
13. **Where is JSONB useful?** Tool results, report schemas and experiment outputs vary in shape. Ownership and lifecycle fields stay relational and indexed.
14. **Why Alembic instead of table creation at startup?** Migrations express ordered schema transitions. The container runs pending revisions and fails startup if they cannot be applied.
15. **How does a citation survive document replacement?** Evidence stores a run-local snapshot and version metadata. Replacement changes the search index without rewriting old reports.
16. **Why store only a session digest?** The browser holds the bearer credential. A database session lookup uses the digest. Logout deletes that lookup record.
17. **Why is CSRF protection needed with HTTP-only cookies?** Browsers attach cookies automatically. A state-changing request must also present the session's separate CSRF value.
18. **Where is object-level access checked?** The repository joins the requested child to the authenticated user's project. Tool execution repeats the check in its own connection.
19. **How do you constrain GitHub requests?** Accept validated repository names, build URLs on a fixed host, forbid redirects, and allow credentials only for the configured owner and repository.
20. **What is a limitation of regex redaction?** It recognizes known patterns only. A novel token may pass through and a legitimate number may be obscured. Test both misses and false positives.

## Retrieval and embeddings

21. **What is RAG here?** The system retrieves project passages and supplies attributed excerpts to synthesis. It does not retrain the model.
22. **Why combine keyword and vector search?** An exact exception class may be highly diagnostic. A trained vector model can connect a symptom to differently worded guidance.
23. **How does the demo encoder differ from a trained model?** It maps words into a fixed number of buckets and normalizes frequencies. Collisions and absent synonym relationships limit interpretation.
24. **How is cosine distance used?** PostgreSQL orders authorized rows by vector cosine distance. Smaller distances rank first.
25. **Why reject profile mismatches at equal dimension?** Two encoders can assign different meanings to the same coordinate. Equal width alone cannot establish comparability.
26. **Why overlap chunks?** Boundaries can separate a symptom from its suggested test. Overlap preserves some continuity at the cost of duplicate context.
27. **How is fusion calculated?** Add one divided by sixty plus the one-based rank from each ranking containing the chunk. An item present near the top of both receives two contributions.
28. **Why avoid a fixed similarity cutoff?** The distribution depends on the encoder, corpus and query. An unevaluated cutoff may drop the only supporting passage.
29. **When would you add HNSW?** When exact-scan latency becomes material at realistic per-project sizes. Compare approximate recall, latency, memory and ingest costs.
30. **Can a valid citation still be wrong?** Yes. Membership proves that the referenced item was collected. A reviewer must assess whether it supports the claim.

## Agent behavior

31. **What makes the live investigation agentic?** The provider chooses a registered tool or stops after observing earlier results. The fixed experiments provide comparison controls.
32. **What happens if the model supplies a user ID?** Strict input schemas reject extra fields. The trusted principal comes from the stored incident owner.
33. **How does a tool differ from the job worker?** The tool performs an authorized read. The worker owns state transitions, event writes and report persistence.
34. **How do you respond to an unavailable GitHub API?** Record the tool failure, keep existing observations and allow another lead. Display the limitation in the report.
35. **What prevents endless retries?** Iteration, time, tool and token budgets combine with normalized call signatures and bounded retries.
36. **Why can cancellation leave an HTTP call in flight?** A thread timeout stops waiting. It cannot forcibly interrupt every library operation. The final state check prevents cancelled reports from being committed.
37. **How do you handle malformed model output?** Parse the schema, validate source IDs and retry within budget. A fallback records a limitation and withholds a primary cause.
38. **Why omit model reasoning from the timeline?** Tool purpose, parameters, bounded results and sources support debugging without storing private deliberation.
39. **What would convince you a deployment caused a regression?** Match release timing and changed code to the failing path, then reproduce the difference or obtain another independent signal.
40. **What happens after a restart?** Queued work remains available. Running work is marked interrupted. Completed reports and evidence remain queryable.

## Evaluation and operations

41. **How do Recall@5 and Precision@5 differ?** Recall divides retrieved relevant documents by all expected documents. Precision divides relevant hits by five. One expected runbook can produce perfect recall and 20% precision.
42. **What does MRR identify that hit rate misses?** Hit rate records any success in the list. Reciprocal rank rewards placing the first relevant result earlier.
43. **Why did offline accuracy stay constant?** The deterministic diagnosis rules read the same log signatures. Retrieval changes the evidence pool but those rules do not reason over documents.
44. **Which failure is most informative?** A background cache error was misattributed to a billing export. Correlation IDs and a check for the affected service could reduce that mistake.
45. **How do you prevent answer leakage?** Keep labels out of the investigation service, use neutral document names, isolate the experiment account and supply only incident inputs. Author familiarity with cases is still a validity risk.
46. **Why preserve null costs?** An offline run has no billable provider usage to report. A missing provider measurement cannot be interpreted as zero cost.
47. **What are the limits of the measured P95?** It describes these cases, hardware and providers. It excludes setup and report persistence and cannot predict live network latency.
48. **Why SSE instead of WebSockets?** Progress is server-to-client. Event IDs support replay, while cancellation and edits remain ordinary HTTP requests.
49. **How does Compose prevent startup races?** The API waits for database health and applies migrations. Nginx depends on API readiness. Health checks verify each service.
50. **What changes first when scaling horizontally?** Replace process-local recovery and rate limits with worker leases and shared quotas. Multiple startup routines must not fail another process's active work.
