# ADR 003 · Pass the five authorized search hits to the existing verifier

**Accepted for the local evaluation on 1 January 2027 UTC.**

## Decision

The original implementation returned five search results but sent only three to the model. An answer in Spanish failed because its requested passage was the fourth result. Keep the existing first-stage evidence selection, the second support decision, and the exact quotation validation. Allow all five permission-filtered candidates. The answer screen now distinguishes keyword results and model selection, and asks the reader to check the attribute requested.

## Comparison

The table uses fixed cases and the same model. Each trial used five candidates. The 32 paired questions and the earlier runs were available during development. The [scores](../../eval/selection.json) record each selection function digest and the failed question IDs. The variant tests were run on the same machine. No result is a controlled measure of production latency.

| Variant | Change to selection or verification | Paired | Original development | Earlier additional |
| --- | --- | --- | --- | --- |
| A | Require an explicit short span and attribute | 26/32 | 27/30 | 8/12 |
| B | Choose an attribute without asking the model to transcribe it | 30/32 | 26/30 | 10/12 |
| C | Compare requested and documented attribute labels | 21/32 | 23/30 | 11/12 |
| D | Retain the original selector and exact quotation check | 29/32 | 30/30 | 12/12 |
| E | Require a check of units and relationships | 29/32 | 29/30 | 12/12 |
| F | Ask whether a missing fact is needed | 26/32 | 30/30 | 11/12 |
| G | Distinguish direct, related and unrelated passages | 27/32 | 29/30 | 10/12 |

Choice D was the only five-candidate alternative to preserve both earlier pass counts. It also increased the paired result by one case over the original three-candidate pipeline. The selected configuration was frozen before measuring the print-studio corpus. No dataset-specific keyword rule, special answer or manually adjusted score was added.

## Costs and unresolved errors

The wider context used more input tokens. The local model has a 4,096-token context. Long passages or complex Unicode input can still exceed a provider limit. The system abstains on a provider failure and charges a conservative reservation to the local token budget when consumption is unknown. Such failures cannot count as correct abstentions in the revised evaluator.

A quoted percentage may describe a different measure. A handover note may specify an update time and omit a retention policy. Three such errors remain visible on the paired set. The application is a tool for reviewing evidence. It cannot certify policy correctness, operate on a private customer's corpus or replace a human decision.
