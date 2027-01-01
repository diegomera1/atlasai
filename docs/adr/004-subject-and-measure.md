# ADR 004 · Check what the number measures

Accepted for the local demo, 1 January 2027 UTC.

## Problem

A paragraph can quote an entirely real number while answering another question. The most expensive failure in this demo is a plausible claim with a valid source link. In the first bilingual handbook review, B14-en and B14-es returned the size of a pilot when asked for a target conversion rate. B16-es confused a timestamp with a retention period.

## Decision

Keep the retrieval algorithm, test labels and scoring rules fixed. Run authorization before ranking and restrict the model to the same five candidates. For a question about duration, price, time or proportion, the verifier sees the source heading and sentences that contain the requested kind of value. It names the subject requested and the subject measured in two short, structured fields before classifying support. The application discards both strings. Only a literal, authorized source excerpt can become an answer.

The server also evaluates the exact proposed quote. It withholds a duration attached to a different action, a percentage about another metric, or a clock time that does not cover an explicit weekday or location in the same statement. It records a category in `trace.missing_measure`. The original question, role boundaries, cost reservation and human approval path stay unchanged. The fallback has the deterministic guards and does not run the model verifier.

## Tradeoffs

- A stricter first prompt fixed six observatory cases while rejecting six previously supported answers across the other suites. A less strict check restored those answers and admitted four unsupported claims in Spanish.
- Separate subject fields reduced that set to one. Requiring the time and its requested qualifier in the same sentence resolved the last observed error. The [comparison](../../eval/verification-selection.json) includes every run in these rounds.
- The extra output consumes local tokens. One model performs both calls. Common errors can survive both, and the short vocabulary of units, activities, weekdays and compass directions is incomplete.
- A valid duration split across two sentences can be withheld. The assistant should abstain in that case and allow a reader to open the authorized source.

## Next test

Have a person outside the development loop prepare new bilingual documents and withheld answers, including conditional dates and exceptions. Freeze the data, record the first run, inspect both false acceptances and false refusals, and only then consider changing the policy.
