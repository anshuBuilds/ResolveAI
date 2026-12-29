# Evaluation protocol

The v2 suite under `backend/evaluations` contains 36 synthetic incidents, four service contexts and 14 shared runbooks. It covers 14 failure families plus insufficient evidence. Log inputs are embedded in cases. The sample loader supplies a confirmed historical record and the GitHub fixture adapter supplies two changes, including an unrelated documentation change. The evaluator owns a separate labels file. It translates fixture line IDs to database log IDs after ingest. Model input excludes label data, case IDs, useful tools and split names.

Run inside the API container using the README commands. For host execution, work from `backend` with a seeded local database.

```sh
uv run python -m app.evaluation.run --strategy baseline
uv run python -m app.evaluation.run --strategy keyword
uv run python -m app.evaluation.run --strategy vector
uv run python -m app.evaluation.run --strategy hybrid
uv run python -m app.evaluation.run --strategy agent
uv run python -m app.evaluation.run --strategy all --split test
uv run python -m app.evaluation.compare
```

The default split is dev. Use `--split all` for full regression coverage. Choose `--limit 2` for a quick check. The evaluator creates temporary projects under a random isolated account, uses real database retrieval, stores results for the selected owner, and removes its temporary account in a finally block. A killed CLI may leave temporary rows. JSON and CSV outputs go to `evaluations/reports` relative to the working directory. Each result records model, prompt, fixture version, split, ordered cases, chunk profile, top K and timestamp.

## What changes between experiments

The baseline receives the incident and error summary. Keyword, vector and hybrid also retrieve runbook passages. Agent runs use dynamic tools and hybrid retrieval. The offline provider bases its diagnosis on observed log signatures. Only live synthesis can measure whether a model uses retrieved context effectively. The initial 30 cases matched the rules too closely. Six harder examples were added for v2. The test split is separated in code, but its author has seen the fixtures. Treat this as regression testing. Independent validation requires fresh incidents and reviewers.

## How to interpret the numbers

- Recall@K divides retrieved relevant documents by all labeled relevant documents. Precision@K divides hits by K, even for short lists. Reciprocal rank uses the first hit, with zero for a miss. Hit rate counts queries with any hit. Aggregate only queries with relevant documents. Deduplicate by document ID.
- Category accuracy compares the normalized primary diagnosis against the expected category. Null maps to none. Alternative hypotheses aid manual review. Abstention accuracy checks whether a primary cause was withheld when required. Unusable fallback outputs fail both checks.
- Citation validity checks identifier membership. Evidence coverage counts required log lines cited in observations or hypotheses. Structured validity measures usable non-fallback reports. Semantic support cannot reliably be inferred from identifier equality, so no automatic unsupported-claim percentage is displayed.
- Completion counts usable reports with a proposed cause or expected abstention. Useful selection is recall over labeled useful tools. Unnecessary calls count tools outside that set. Tool recovery uses only cases with a failed tool. Repeats, steps, duration and budget exhaustion come from actual execution.
- Timing begins after fixture setup, includes tool calls and report generation, and excludes persistence of experiment results. P50 is the median, P95 the nearest rank. Cost is an estimate based on operator-supplied token prices. Missing usage and inapplicable values remain null. Index setup usage is recorded separately.

## Live smoke check

Live calls can incur charges. Only run with explicit spending approval. Set the server's model configuration, `INPUT_PRICE`, `OUTPUT_PRICE` and `EMBEDDING_PRICE` in USD per million tokens. Verify current provider pricing first. An opt-in command has the form `uv run python -m app.evaluation.run --strategy agent --live --limit 1 --cap USD_AMOUNT --email ACCOUNT_EMAIL`, replacing both uppercase placeholders. A preflight reservation uses configured token limits and estimates for indexing and embedding queries. It rejects insufficient caps. This estimate cannot enforce the provider's invoice. Set a provider-side hard limit too. Live CLI runs are restricted to one or two cases. Evaluation always uses fixture commits.

## Human review

Review a sample from every category, including misses and abstentions. Score each dimension 0, 1 or 2, keeping short notes.

| Dimension | 0 | 1 | 2 |
|---|---|---|---|
| Diagnosis | Contradicted | Plausible alternative | Supported cause or justified abstention |
| Faithfulness | Invented observations | Overstated uncertainty or causality | Facts and hypotheses distinguished |
| Citation support | Source contradicts claim | Partial support | Direct support in context |
| Actionability | Unsafe or unrelated | Generic next step | Testable verification and safe action |

For a manual unsupported-claim rate, mark each factual assertion supported, unsupported or uncertain. Divide unsupported by adjudicated claims and report how many remain uncertain. Have a second reviewer adjudicate disagreements.
