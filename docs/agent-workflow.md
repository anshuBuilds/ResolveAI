# Agent workflow

The live planner sees incident metadata, tool definitions, short evidence excerpts and previous tool results. Each iteration requests one native function call or an instruction to finish. The server accepts only registered names, parses typed arguments, enforces ownership and executes read-only transactions. The offline selector branches on available logs, recurring symptoms and release language. Both use the same registry, evidence records and report schema.

| Tool | Boundary |
|---|---|
| get_incident_context | Reported service, severity, environment and description |
| search_logs | Filters clipped to the incident window, with undated fallback |
| get_error_summary | Counts, representative samples and timeline |
| search_runbooks | Project-local retrieval with document metadata |
| search_similar_incidents | Prior human-confirmed resolutions |
| get_recent_commits | Fixture or bounded GitHub history |
| get_commit_diff | Only a SHA already seen in evidence |

Defaults are eight iterations, twelve total tool attempts, ten seconds per tool, 120 seconds per investigation, one retry, two workers and a 32,000-token planning budget. Byte-based reservations deliberately overestimate ordinary English inputs and include response allowances. Real usage is separate. The iteration bound usually binds before the tool count. Duplicate calls are rejected and repeated attempts terminate the loop. Cancellation prevents subsequent writes, but a running network call can finish in its bounded thread.

A structured report can have a null cause. Unsupported claims, missing sources or exhausted budgets yield partial reports or explicit failures. A log signature is a lead. A recent commit is another lead. Neither becomes a confirmed resolution automatically. Events contain purpose summaries and outcomes only. The SSE client reconnects using event IDs, invalidates cached data and falls back to polling.
