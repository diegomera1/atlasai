# ADR 001 · A citation must survive re-indexing

**Accepted for this single-host lab**

## Decision

Store immutable normalized revisions and fragment offsets in SQLite. Store original bytes by content digest in a private R2 binding or a local filesystem fallback. A role check precedes retrieval, direct citation lookup and download. A version update atomically changes the current pointer after processing. Identical content reuses the revision. Earlier citations continue to reference their original source.

The local pipeline embeds normalized, eligible passages with multilingual E5 and computes cosine similarity. The hybrid ranking combines 0.70 cosine, 0.18 normalized BM25 and 0.12 lexical coverage. It returns five candidates. Originally three were presented. The [updated selection](003-candidates.md) shows up to five to Qwen with distinct title, section and text fields. Structured output contains a selected label and a quotation. A second invocation reviews support from the original section. The service independently validates the string against the stored source, revision and offsets. An unavailable model or invalid quotation yields no answer. A literal quote can still be irrelevant to the specific question.

## Tradeoffs

The source of truth and the permission check stay in one process. Linear vector search is appropriate for this tiny collection. An inverted index, background ingestion, multi-tenant access policies and removal workflows would be required at scale. Model selection cannot prove semantic truth. The second prompt shares the same model and may share its biases.

## Optional edge path

`worker/index.ts` also contains a disabled path for [Workers AI embeddings](https://developers.cloudflare.com/workers-ai/models/bge-m3/), [AI Gateway](https://developers.cloudflare.com/ai-gateway/usage/providers/workersai/) and [Vectorize](https://developers.cloudflare.com/vectorize/reference/client-api/). It separates reader and reviewer namespaces before querying and discards stale or unauthorized IDs again at local lookup. The optional BGE-M3 adapter expects 1,024-dimensional vectors, whereas the local E5 model produces 384. Never mix those indexes.

No remote AI or Vectorize binding is present in the default configuration. Tests use fakes for the cloud path and exercise the local R2 binding through Wrangler. A future integration would need independent approval for accounts, allowed material, retention, indexing and cost. Cloudflare documents that [Workers AI is remote even in local development](https://developers.cloudflare.com/workers-ai/configuration/bindings/).
