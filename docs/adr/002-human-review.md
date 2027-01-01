# ADR 002 · Keep proposals separate from decisions

**Accepted**

Untrusted text may include requests that look like instructions. A pattern check blocks known input forms and quarantines matching document paragraphs before indexing. This is only one layer. The model has no executable actions. The server checks evidence IDs and access again.

The MCP process always acts as a reader. Without a capability flag it exposes only question answering and citation lookup. With explicit local permission it can propose a review. Proposals are deduplicated by creator, exact fragment and note. Only a reviewer persona using the web API may record a decision. An approval checks the current source version and runs within a serialized write. A stale proposal can be rejected, but cannot be silently applied to a later revision.

Approving records an internal decision. It does not alter documents or contact another person. The demo role switch is suitable for a single-person walkthrough. A real two-person control would require authenticated, distinct users and secure identity provisioning.
