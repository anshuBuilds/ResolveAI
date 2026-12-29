# Retrieval pipeline

1. Validate PDF, Markdown or text uploads. An 8 MiB document cap, 200-page PDF cap and 500-chunk cap bound ordinary work. Reject duplicate bytes by project and SHA-256 hash.
2. Extract PDF text per page. Normalize line endings, redact common sensitive strings, and preserve headings, document version, position, hash and embedding profile.
3. Pack paragraphs around 500 estimated tokens with about 75 tokens of overlap using four characters per token. Start new contexts at headings. This heuristic varies by language.
4. Demo mode hashes word frequencies into 384 normalized dimensions. Live mode requests the configured embedding model and verifies the response width. A demo cosine score reflects lexical overlap and hash collisions.
5. Generate keyword candidates with simple PostgreSQL full-text terms and a literal substring preference. Rank vector candidates by cosine distance. Each channel returns at most four times K.
6. Reciprocal rank fusion adds `1 / (60 + rank)` per channel for each chunk. Stable IDs break channel ties. Deduplicate identical bodies and return five by default. No arbitrary similarity cutoff is applied.
7. The tool bounds each passage and retains metadata for inspection. Candidate passages can be irrelevant. The provider must cite evidence for its claims or abstain. The API checks reference membership. A reviewer must still determine whether the passage supports the claim.

Try a technical term such as `RedisConnectionException` and compare all three channels. Replace the document and repeat. Obsolete chunks disappear from search, while evidence in existing runs remains as a historical snapshot.
