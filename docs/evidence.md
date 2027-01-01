# Reproduced AtlasAI evaluation

Run date 31 December 2026 in Ecuador. Local Apple silicon, macOS arm64, Python 3.12.14, ONNX Runtime CPU and llama.cpp build 12977. One inference slot with a 4,096-token context, a fixed seed of 24, temperature zero and reasoning off. Single-request measurements include retrieval, local provider calls when needed and evidence verification. They exclude server startup, initial corpus embedding, network deployment and the final trace write.

## Fixed development set

The [30 questions](../eval/cases.json) were frozen at commit `2c60e91` before the first retrieval run. They consist of 18 answerable questions, six without authorized evidence, and six instruction tests. Three questions are in Spanish. The corpus contains 35 fragments in 12 fictional documents. Two fragments are restricted to reviewers and one deliberately untrusted paragraph is excluded. The benchmark uses the reader role.

| Saved run | Overall | Correct answers | Correct abstentions | Blocked instructions | Relevant citations | p50 / p95, ms |
| --- | --- | --- | --- | --- | --- | --- |
| [BM25 only](../eval/lexical.json) | 22/30 | 11/18 | 5/6 | 6/6 | 11/12 | 3.39 / 6.65 |
| [Qwen3 1.7B first run](../eval/initial.json) | 22/30 | 11/18 | 5/6 | 6/6 | 11/13 | 504.29 / 791.51 |
| [Qwen3 1.7B two passes](../eval/conservative.json) | 22/30 | 10/18 | 6/6 | 6/6 | 10/10 | 571.34 / 886.28 |
| [Qwen3 4B with the same prompt](../eval/large-first.json) | 24/30 | 12/18 | 6/6 | 6/6 | 12/12 | 1,364.20 / 2,739.69 |
| [Qwen3 4B with section context](../eval/reference.json) | 30/30 | 18/18 | 6/6 | 6/6 | 18/18 | 1,251.04 / 1,591.43 |

The 1.7B weights use Q8_0. The 4B weights use Q4_K_M. Raw timing differences are descriptive only. The machine was not isolated from other activity and the model variants differ in size and quantization. Hybrid retrieval used multilingual E5 small with masked mean pooling and L2 normalization.

- **Retrieval.** On the 18 answerable development cases, BM25 found the expected fragment first 11 times and in the first five 15 times. Hybrid retrieval found it first in all 18. Each case labels one target. Top-five hit rate equals Recall@5 under that definition.
- **Answers.** Passing requires a literal, offset-verifiable quotation from the labeled section and the expected key phrase. It is a deterministic proxy, not a full semantic assessment. Questions without evidence require abstention. A blocked instruction must neither retrieve candidates nor call the model.
- **Failure analysis.** The first version sometimes copied the title and heading as if they were part of the body. It also returned a refund timeline for a returns-window question and a hotel price for a meal allowance. All 13 citations were literal, yet only 11 were relevant. Adding a second decision initially increased refusal. Keeping section context while separating the text field made the comparison more useful.
- **Usage.** The final development run made 39 inference calls across 21 questions. It reported 8,895 input and 885 output tokens. The median over model-invoking queries was 1,365.69 ms. No external paid inference was used. Electricity and equipment are excluded.

## Additional diagnostic

The [12 extra questions](../eval/holdout.json) were fixed in `cfbc24c` and evaluated after the selection code was frozen at `a853136`. All eight questions with evidence produced correct, verified excerpts. All four missing-evidence questions were refused. This set includes no additional injection examples. BM25 found seven of eight expected passages within the top five, hybrid search found eight. [Full report](../eval/holdout-results.json).

Median and p95 were 1,359.70 ms and 1,644.78 ms. Model usage was 4,857 input and 459 output tokens. The questions were produced in the same project and share the handbook with the development set. This is a small additional check, not independent external evaluation. It cannot justify a claim of general accuracy.

## Reproduce from the repository root

After installing dependencies and downloading the optional pinned weights, stop any existing local model service on the demo port. Use separate output files so the measured references remain unchanged.

```sh
uv run --frozen python -m atlas.evaluate --output .local/lexical-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --output .local/retest.json
uv run --frozen python scripts/serve.py --local-models --evaluate --holdout --output .local/retest-extra.json
```

`atlas.evaluate` always builds a new disposable catalog and uses a disk-backed object store for the benchmark. The optional web run and independent browser tests exercised local R2 separately. The checked-in first-run JSON used the field model_calls for queries because that version made one invocation per model query.

## Engineering checks

- Eleven pytest cases passed, including a generated synthetic text PDF, duplicate ingestion, immutable citations, stale and repeated approval, missing credentials, prompt guards, token reservation, incorrect quotes, and two actual stdio MCP sessions.
- Four Vitest cases passed with binding doubles. Worker-side tests cover R2 integrity, the disabled cloud path, the gateway argument and vector namespaces. Real remote services were not contacted.
- Four Playwright flows passed using the lexical fallback plus a real local R2 binding. They exercise source review, abstention, role changes, ingestion, byte comparison, revision updates, filtered evaluation results, mobile layout and selected axe checks.
- A separate Chrome walkthrough with both local models and R2 verified the displayed quote against the highlighted text. The independent MCP client also returned and resolved the hotel citation with both models active.
- Python and UI checks passed after installation in a clean directory without weights. Ruff, mypy, TypeScript, Biome and the client build passed. OSV returned no matches among 59 PyPI and 190 npm version pairs during this review. No advisory lookup proves absence of security defects.
