# Contributing
Start from the latest stable branch. Use a short-lived branch with a focused name such as `feat/error-sampling`. Use Conventional Commits and explain design trade-offs in the PR. Include regression tests and review the staged diff for generated files or sensitive data. See the README for local checks. Keep migrations append-only after release.
For retrieval changes, compare the same development cases under the same model and budget. Reserve the test split for final checks. Document dataset changes. Do not include credentials or real incident data in issues, tests, screenshots or pull requests.
Before merging, review CI, the API contract and the recovery path. Maintainers should enable required checks on main and create signed version tags only for verified releases.
