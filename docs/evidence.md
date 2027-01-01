# Reproduced AtlasAI evaluation

Initial run on 31 December 2026 in Ecuador. Extended checks on 1 January 2027 UTC. Local Apple silicon, macOS arm64, Python 3.12.14, ONNX Runtime CPU and llama.cpp build 12977. One inference slot with a 4,096-token context, a fixed seed of 24, temperature zero and reasoning off. Single-request measurements include retrieval, local provider calls when needed and evidence verification. They exclude server startup, initial corpus embedding, network deployment and the final trace write.

## Current local regression record

The pipeline at **e66c973** ran multilingual E5 and Qwen3 4B Q4_K_M against clean, separate indexes. Model evaluation uses local disk to keep the R2 bridge out of the timing. The browser walkthrough uses a real local R2 binding.

| Fixed set | Passed | Answers | Abstentions | Retrieval top 1 / top 5¹ | Median / p95 ms | Input / output tokens |
| --- | --- | --- | --- | --- | --- | --- |
| [Development](../eval/cases-verified.json) | 30/30 | 18/18 | 6/6 | 18/18 | 1,459.43 / 1,924.29 | 11,091 / 1,027 |
| [Earlier cases](../eval/holdout-verified.json) | 12/12 | 8/8 | 4/4 | 8/8 | 1,432.97 / 2,038.23 | 6,377 / 590 |
| [Handbook pairs](../eval/paired-verified.json) | 32/32 | 16/16 | 16/16 | 14/16 | 1,418.72 / 2,098.87 | 16,538 / 1,397 |
| [Print studio](../eval/studio-verified.json) | 24/24 | 12/12 | 12/12 | 11/12 | 974.71 / 1,969.00 | 10,170 / 716 |
| [Cooperative](../eval/cooperative-verified.json) | 24/24 | 12/12 | 12/12 | 12/12 | 1,396.66 / 1,888.56 | 12,255 / 1,161 |
| [Observatory](../eval/observatory-verified.json) | 24/24 | 12/12 | 12/12 | 12/12 | 1,704.68 / 1,921.95 | 13,015 / 1,541 |

¹ Counts of answerable rows with the labeled fragment in the first position or among the first five. One of the 12 studio answers and two of the 16 paired handbook answers required a lower-ranked candidate.

All 78 expected answers, 62 abstentions and six defined instruction probes matched their labels. The runs involved 135 queries with model inference, 243 calls, 69,446 input tokens and 6,432 output tokens. No external API charge was incurred. This excludes electricity, storage, bandwidth and time. All sets have been used for debugging. The totals do not estimate independent accuracy or service latency.

### Failure history

- [Handbook, five candidates](../eval/paired-results.json) passed 29 of 32. The first numeric guards raised the [same 32 cases](../eval/paired-checked.json) to 32. They also rejected an answerable Spanish proportion in a [new cooperative](../eval/cooperative-first.json), where 22 of 24 passed. The next review restored all 24.
- Six synthetic observatory documents and 24 paired checks were committed at 05d98d7 after the first numeric rules were selected. The [first run](../eval/observatory-first.json) passed 18 of 24. All six mistakes asserted missing facts by reusing an unrelated price, retention period, opening time or refund deadline.
- The [iteration log](../eval/verification-selection.json) records 35 runs across seven revisions. The strict verifier passed the 24 observatory cases and lost six previously supported answers. Retaining the section heading restored them but admitted four missing facts. A structured subject comparison left M03-es. The final weekday and location check blocked the clock time attached to the wrong entrance. See [ADR 004](adr/004-subject-and-measure.md).
- [Earlier output](images/diagnostic.png) · [Withheld rate](images/withheld.png) · [Final observatory report](images/observatory.png). New, independently labeled cases are still needed.

## Earlier bilingual checks and a second collection

The [32 paired cases](../eval/paired.json) represent 16 questions in both English and Spanish. Eight underlying questions have a labeled section and fact. Eight ask about missing information near a related passage. The labels were fixed before the comparison. They became development data when used to choose the revision.

| Method | Passed | Correct answers | Correct abstentions | Relevant citations | Median / p95 in ms |
| --- | --- | --- | --- | --- | --- |
| [Keywords and first excerpt](../eval/paired-original-lexical.json) | 18/32 | 5/16 | 13/16 | 5/8 | 1.98 / 2.72 |
| [Hybrid search and first excerpt](../eval/paired-original-retrieval.json) | 14/32 | 14/16 | 0/16 | 14/32 | 9.64 / 11.45 |
| [Original model with three candidates](../eval/paired-original-hybrid.json) | 28/32 | 15/16 | 13/16 | 15/18 | 1,256.53 / 1,522.48 |
| [Selected model with five candidates](../eval/paired-results.json) | 29/32 | 16/16 | 13/16 | 16/19 | 1,427.08 / 1,733.62 |

The five-candidate run passed 15/16 in English and 14/16 in Spanish. It used 56 model calls, 16,510 input and 1,237 output tokens. The previous version used 52 calls, 12,686 input and 1,083 output tokens. The extra context improved B08-es because the correct fragment was fourth. This is a tradeoff in context size and observed cost per question. No external inference charges were incurred.

Three [failed cases](images/diagnostic.png) still returned a literal excerpt. B14-en and B14-es confused the size of a pilot with the conversion threshold for expansion. B16-es found the time to record in a handover rather than a missing retention period. Every displayed quote in this run matched the source text, but three did not establish the requested fact.

### Selection and unseen documents

Seven alternatives were compared with the same local model. The [selection record](../eval/selection.json) preserves the counts and error IDs. Variant B reached 30/32 on the paired questions while losing four originally calibrated cases and two additional cases. Variant D retained 30/30 and 12/12 and recovered one Spanish answer. It forwards up to five authorized passages to the original quote selector. The [decision record](adr/003-candidates.md) explains the alternatives and limits.

Six [synthetic print-studio documents](../eval/studio/manifest.json) and [24 checks](../eval/studio-cases.json) were committed at `686fdca` before the selection. The implementation was frozen at `176171d` before this separate run. A new temporary index contained only these six documents. The [observed print-studio result](../eval/studio-results.json) was 12/12 answerable cases and 12/12 correct abstentions. This is 12 underlying questions, each in two languages. The hybrid search placed 11 of 12 answerable fragments first and all 12 in the first five. Median response time was 982.83 ms and p95 was 1,466.11 ms. The run used 10,146 input and 654 output tokens in 34 calls. Costs exclude hardware, electricity and labor.

The [30-case rerun](../eval/calibration-regression.json) and [12-case rerun](../eval/added-regression.json) reproduced their previous pass counts. Both sets were used to check candidate selection. All datasets were authored in the same project. There is no independent customer validation. Answers are deterministic source excerpts, and exact-span verification alone cannot establish relevance.

## Original development set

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

## Original additional diagnostic

The [12 extra questions](../eval/holdout.json) were fixed in `cfbc24c` and evaluated after the selection code was frozen at `a853136`. All eight questions with evidence produced correct, verified excerpts. All four missing-evidence questions were refused. This set includes no additional injection examples. BM25 found seven of eight expected passages within the top five, hybrid search found eight. [Full report](../eval/holdout-results.json).

Median and p95 were 1,359.70 ms and 1,644.78 ms. Model usage was 4,857 input and 459 output tokens. The questions were produced in the same project and share the handbook with the development set. This is a small additional check, not independent external evaluation. It cannot justify a claim of general accuracy.

## Reproduce from the repository root

After installing dependencies and downloading the optional pinned weights, stop any existing local model service on the demo port. Use separate output files so the measured references remain unchanged.

```sh
uv run --frozen python -m atlas.evaluate --output .local/lexical-check.json
uv run --frozen python -m atlas.evaluate --paired --output .local/lexical-pairs-check.json
uv run --frozen python -m atlas.evaluate --paired --retrieval-only --output .local/search-pairs-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --paired --output .local/paired-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --studio --output .local/studio-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --output .local/retest.json
uv run --frozen python scripts/serve.py --local-models --evaluate --cooperative --output .local/cooperative-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --observatory --output .local/observatory-check.json
uv run --frozen python scripts/serve.py --local-models --evaluate --holdout --output .local/retest-extra.json
```

`atlas.evaluate` always builds a new disposable catalog and uses a disk-backed object store for the benchmark. The optional web run and independent browser tests exercised local R2 separately. The checked-in first-run JSON used the field model_calls for queries because that version made one invocation per model query.

## Engineering checks

- 59 pytest cases passed, including a generated synthetic text PDF, duplicate ingestion, immutable citations, stale and repeated approval, missing credentials, prompt guards, token reservation, incorrect quotes, and two actual stdio MCP sessions.
- Four Vitest cases passed with binding doubles. Worker-side tests cover R2 integrity, the disabled cloud path, the gateway argument and vector namespaces. Real remote services were not contacted.
- Six Playwright flows passed using the lexical fallback plus a real local R2 binding. They exercise source review, abstention, role changes, ingestion, byte comparison, revision updates, filtered evaluation results, mobile layout and selected axe checks.
- A separate Chrome walkthrough with both local models and R2 verified the displayed quote against the highlighted text. The independent MCP client also returned and resolved the hotel citation with both models active.
- Python and UI checks passed after installation in a clean directory without weights. Ruff, mypy, TypeScript, Biome and the client build passed. OSV returned no matches among 59 PyPI and 190 npm version pairs during this review. No advisory lookup proves absence of security defects.

The revised evaluator excludes service errors from valid abstentions. A new test recalculates counts and latency summaries, verifies dataset and document digests, and checks for missing runs. The interface requests the available run labels from the API, including the previously unavailable first 4B report. A browser test selects every report.
