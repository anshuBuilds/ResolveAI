# Security model

Passwords use Argon2id. A random bearer value travels only in the HTTP-only session cookie. PostgreSQL stores its SHA-256 digest, a separate CSRF value, account ID and expiry. The browser sends the CSRF value as a header on mutations. Cookies use strict SameSite, a twelve-hour expiry and the Secure flag in production. Logout deletes the server session. Registration and login require same-origin JSON in the UI. The seed command is development-only and rotates the reserved demo account's random password.

All application objects are looked up by owner through project joins. Foreign identifiers return 404. A user ID is never part of a tool's parameter schema. The service rejects extra arguments and validates the incident and project under a read-only transaction. Only the orchestrator can persist investigation state. There is no shell, rollback, write query or deployment tool.

GitHub calls have a fixed HTTPS API origin and validated owner/repository paths. Redirects are disabled. A private installation can specify one numeric `GITHUB_OWNER_ID` and exact `GITHUB_REPOSITORY` for a server-side `GITHUB_TOKEN` with read-only contents permission. Obtain the ID from the trusted operator's authenticated `/auth/me`. Other projects use unauthenticated access. The adapter bounds history, file count, bytes, retries and timeouts. Rate limits fail that tool. A listed commit is a lead, not proof of causation.

The most consequential remaining risks are data exposure and model trust. Logs, commits and documents can contain secrets or embedded instructions. Normalize and redact before storing logs and exposing excerpts. Prompt instructions alone are insufficient. Authorization, source membership, output schemas and budgets are enforced independently. Treat a valid citation as a pointer, not a guarantee of truth.

## Operational limitations

- Regex redaction misses unknown secrets and can mask legitimate values. Multipart handling can temporarily spool uploads on disk. Use sanitized inputs, encrypted temporary storage and a protected PostgreSQL volume. Keep sensitive text out of incident descriptions and resolutions.
- PDF extraction happens in the application process. Size and page limits do not fully mitigate decompression or CPU exhaustion. Add isolated parsing and malware scanning for untrusted tenants.
- HTTP request limits are process-local. A proxy can group clients under one address. Enforce per-account quotas and request sizes at a trusted gateway. Disable uncontrolled public registration before a public deployment.
- Deleting an indexed document removes its chunks. Prior reports retain evidence snapshots. Design a retention and erasure workflow before ingesting regulated data.
- Live mode transmits selected content to the configured provider. Review retention, location, outbound hosts and contract terms. Provider API keys belong only in server configuration.
