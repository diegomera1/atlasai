# AtlasAI

**In development** · Verified local demonstration · [Español](README.es.md)

[Watch the local demo · 64 s](docs/demo.mp4) · [English captions](docs/demo.en.vtt) · [Subtítulos en español](docs/demo.es.vtt)

A handbook assistant for questions where the source matters more than fluent phrasing. The browser displays a literal answer beside the exact document revision, paragraph and offset. A reviewer can inspect a proposal. Neither the model nor the MCP tools can approve it.

![Question with a highlighted source and recorded latency](docs/images/evidence.png)

## Run locally

Use Python 3.12, uv, Node 24 LTS and a POSIX shell. From a clean checkout, start in lexical mode without downloading weights.

```sh
uv sync --frozen
npm ci --ignore-scripts
npm run build
npm run dev
```

Open [127.0.0.1:6213](http://127.0.0.1:6213). Default mode uses BM25, deterministic passage selection and a local R2 binding. To run without Wrangler, use `uv run --frozen python scripts/serve.py --disk`. The two storage modes are for local study. Use separate demo data if switching storage backends after ingesting new material.

### Full local model path

Install [llama.cpp](https://github.com/ggml-org/llama.cpp) with `llama-server` on PATH. Stop the previous server. The following optional command downloads about 3 GB of public model files from the publishers. Files are pinned by revision and SHA-256 and excluded from Git.

```sh
uv run --frozen python scripts/fetch_models.py
uv run --frozen python scripts/serve.py --local-models
```

The second command verifies those files and starts a local-only language-model server, R2 Worker and FastAPI. Ports 6513 and 6313 are private to the application. Stop with Ctrl+C. Models are loaded offline. Access to a paid model or hosted index is not required.

## Trace one decision

1. Ask “What is the nightly hotel limit, including taxes?” Compare the returned sentence with the highlighted passage and its immutable version.
2. Try the [Spanish question](docs/images/cross-language.png). The original English quote remains unchanged. Ask about the stock price to see an abstention.
3. Use **Request review** on a source. Switch the demo role to Reviewer. Open Reviews and inspect the referenced revision. Only a deliberate human confirmation records a decision. It never modifies the source.
4. As reviewer, upload a synthetic UTF-8 text, Markdown or text-based PDF. Upload a new revision. Previously issued citations still resolve to their own revision.
5. Open Evaluations. Compare B14-en in **Bilingual review** with **Handbook · final review**. The original pilot percentage is visible in the older run. The newer run explains why it withheld the answer. Compare **Observatory · first run** and **Observatory · final review** with the failed-only filter.

[Initial view](docs/images/library-home.png) · [Instruction refusal](docs/images/blocked.png) · [Review queue](docs/images/review.png) · [Measured runs](docs/images/evaluation.png) · [Mobile](docs/images/mobile.png)

## Engineering walkthrough

![Does the quote prove the answer?](docs/decision.en.svg)

Inspect B14-es. A real sentence gives the pilot size but omits the conversion threshold. The verifier checks the subject, measurement, source version and literal quote. Earlier failures are preserved alongside the final results. These cases were used during development.

[Reproduce the checks](docs/evidence.md) · [Study guide](docs/study.md) · [AI assistance](docs/AI-ASSISTANCE.md)

## Architecture

```mermaid
flowchart LR
    UI[TypeScript and React] --> API[FastAPI sessions and policy]
    MCP[Reader-scoped MCP stdio] --> Core[Evidence service]
    API --> Core
    API --> Extract[Extract and version]
    Extract --> Store[Local R2 or disk]
    Extract --> DB[(SQLite revisions and vectors)]
    Core -->|allowed fragments| DB
    DB --> Rank[BM25 and multilingual E5]
    Rank --> Select[Local Qwen selector]
    Select --> Verify[Support check and exact span]
    Verify --> UI
    Core --> Pending[Pending proposals]
    API -->|reviewer only| Pending
```

The optional Cloudflare path for embeddings, AI Gateway and Vectorize is disabled and only tested with local binding doubles. Workers AI has no local inference simulation. The normal demo makes no Cloudflare inference requests. See [storage and model choices](docs/adr/001-grounding.md).

## Results and limits

A five-candidate model originally passed **29 of 32** bilingual handbook checks. A literal quote about a pilot group gave the wrong rate. After adding measurement and subject checks, the same set passed **32 of 32**. The first separate observatory run still missed **6 of 24**. Comparing the subject and qualifying each clock time resolved the six observed failures.

The latest local run matched all **146 synthetic regression checks** across six sets. These include 78 supported questions, 62 missing facts and six instruction probes. The sets were reused during development. This score measures those fixtures only. [Raw reports, mistakes, timings and token counts](docs/evidence.md) · [Why the verifier changed](docs/adr/004-subject-and-measure.md)

The system selects and checks an excerpt from one passage. It does not generate unrestricted advice, perform cross-document synthesis or guarantee that a document is true. The two inference calls share a model. Quarantine checks are limited patterns. Roles are intentionally selectable for this demonstration. Do not expose this service publicly.

## Developer checks

```sh
npm run lint
uv run --frozen python -m pytest -q
npm test
npx playwright install chromium
npm run e2e
uv run --frozen python -m atlas.client
```

An installed Chromium-compatible binary can be selected with `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH`. The browser suite runs on 6413 with a separate local Worker on 6414. The [API](docs/api.md) exposes machine-readable OpenAPI at `/api/openapi.json`. See [MCP](docs/mcp.md), [study guide](docs/study.md) and [AI disclosure](docs/AI-ASSISTANCE.md).

The original code is MIT licensed. The local [E5 model](https://huggingface.co/intfloat/multilingual-e5-small) uses MIT, [Qwen3 4B](https://huggingface.co/Qwen/Qwen3-4B-GGUF) and the [smaller comparison model](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) use Apache 2.0. No model weights are redistributed. Fonts and icons remain under their respective licenses.
