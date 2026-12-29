# Engineering decisions

| Decision | Reason | Revisit when |
|---|---|---|
| FastAPI and Pydantic | Typed request validation, OpenAPI and native Python AI SDKs in one service | A team already has a standard runtime that outweighs the integration cost |
| Modular monolith | One transaction boundary and one deployment keep failures observable | Independent teams or heavy ingestion require isolated capacity |
| SQLAlchemy Core | Explicit PostgreSQL joins, ranking and row locks are easy to inspect | Repetitive aggregate mapping begins obscuring business logic |
| PostgreSQL and pgvector | Keep ownership, full text, vector retrieval and evidence consistent | Benchmarks demonstrate a separate index is worth synchronization costs |
| Exact cosine and RRF | Preserve technical identifiers alongside word or semantic similarity without calibrating different score scales | Graded data supports learned reranking or a different fusion constant |
| Native tool calling | The model chooses leads while Python owns permission checks | Complex checkpoint graphs justify LangGraph, or external tool interoperability justifies MCP |
| Bounded loop | Cap time, repeated calls and provider spend, and allow partial reports | Long investigations require durable resumable steps |
| Structured reports | Validate shape and cite recorded evidence before persistence | Human review reveals unsupported claim patterns requiring deeper verification |
| Database-backed worker | Low operational overhead with restart visibility | Multiple replicas require leases, independent workers or a durable queue. Redis can support shared rate limits and caching |
| Repeatable evaluation | Expose regressions and misleading evidence rather than relying on a single demo | New services and failure categories require fresh held-out examples |
| SSE plus replay | Progress flows in one direction, and the same saved data supports refresh | High fan-out makes connection and polling costs material |

## A concrete trade-off

A short incident query might contain an exact exception type and a vague symptom. A semantic model may prefer passages describing the symptom. Keyword search may find the exact class in a generic appendix. Fusion rewards passages that both channels rank highly. In the offline suite, hybrid Recall@5 matched keyword Recall@5. These results do not establish that fusion wins for every workload.
