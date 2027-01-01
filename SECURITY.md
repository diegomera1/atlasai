# Security policy for AtlasAI

This repository is intended for source review and isolated demonstrations. Run it on loopback. Never expose the demo server or its sample accounts to the internet. Use only local, synthetic fixtures. Do not paste credentials or real records into issues, logs, screenshots or pull requests. Keep local settings and generated data out of Git.

## Trust boundary

Run only on loopback with synthetic material. Demo personas simulate access checks. They are not login credentials. Keep the service keys generated under `.local` private. The inference server never receives tools. The MCP server can only use the reader scope and cannot approve a request. Reject sensitive documents. Content filters are heuristics and cannot make arbitrary document ingestion safe. A public service would need a real identity boundary, sandboxed parsers, retention limits, redacted telemetry and explicit usage authorization.

## Reporting

Report concerns privately to the repository owner through an established private channel. If GitHub private vulnerability reporting is available, use it. Include the affected commit, expected and observed behavior, and a minimal synthetic regression case. Do not test anyone else’s service. If credentials are ever disclosed, notify their owner privately and arrange revocation before any cleanup.

Only the current development branch is maintained. Review security advisories and rerun negative cases before any release.
