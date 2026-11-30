# Compare 20261130T051145Z_dev_dev-baseline-v1 -> 20261130T052016Z_dev_dev-prompt-v2

Common cases: 30

| Metric | A | B |
|---|---|---|
| Cases fully correct (route + all fields) | 28 | 28 |
| Field F1 | 99.4% | 99.4% |
| Field error rate | 0.6% | 0.6% |
| Routing accuracy | 93.3% | 93.3% |
| STP rate | 50.0% | 50.0% |
| False auto-posts | 0 | 0 |
| Evidence coverage | 79.9% | 79.9% |
| Duplicate recall | 100.0% | 100.0% |
| Processing failures | 0 | 0 |
| Field error among auto-posted | 0.0% | 0.0% |
| Model p50 / p95 ms | 6293 / 7693 | 5873 / 7851 |
| End-to-end p50 / p95 ms | 6310 / 7704 | 5890 / 7854 |
| Traces recorded | 30 | 30 |
| Actual API usage (USD) | $0.0184 | $0.0185 |
| Docs with usage / without | 30 / 0 | 30 / 0 |
| Cost per doc | $0.0006 | $0.0006 |
| Cost per 1,000 docs | $0.6139 | $0.6152 |

**Failed in A, passed in B** (1): D01
**Passed in A, failed in B** (1): H04

These lists are outcome changes only. They do not attribute a change to any code change; with a non-deterministic model, a single rerun can pass or fail by chance.

Bucket counts (A -> B):

- field_wrong:bank_swift: 2 -> 2
- route:review->hold_bank: 2 -> 2

## Interpretation note (added by hand, 2026-11-30)

- Single change: extraction prompt extract-v1 (943c60ee67849c97) -> extract-v2 (47e0904a0c8a8c73), one added
  instruction on transcribing bank identifiers. Model, rules, thresholds, dataset and labels v1.1 unchanged.
- Net effect on this run: none. Same accuracy, routing, STP, false auto-posts (0) and false bank holds (2).
- Bank SWIFT on image documents (the targeted bucket):
  - D01: baseline TEJ0PTPL XXX (false hold) -> v2 TEJOPTPL XXX (correct after normalisation; routed to review).
  - H04: baseline correct -> v2 LUMNSGSXXX (dropped G; false hold). Same misread as the first sample run.
  - H08: wrong in both - baseline FJCUNOKXXX (dropped K), v2 FJCUNOKXXXX (dropped K, added X); false hold in both.
  - D02 correct in both; H14/H20 have no bank details.
- One fix and one regression on single runs of a non-deterministic model: no reliable improvement is shown.
  The SWIFT misread on images remains open.
- No bank field returned null where printed in either run, so the null-bank gap (a rules issue, reported
  separately) was not triggered here.
- D02 model latency 20.3 s in v2 (single outlier; baseline 9.0 s). p95 7.9 s vs 7.7 s.
