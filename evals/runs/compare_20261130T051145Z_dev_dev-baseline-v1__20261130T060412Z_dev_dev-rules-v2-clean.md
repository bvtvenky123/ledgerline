# Compare 20261130T051145Z_dev_dev-baseline-v1 -> 20261130T060412Z_dev_dev-rules-v2-clean

Common cases: 30

| Metric | A | B |
|---|---|---|
| Cases fully correct (route + all fields) | 28 | 28 |
| Field F1 | 99.4% | 99.4% |
| Field error rate | 0.6% | 0.6% |
| Routing accuracy | 93.3% | 96.7% |
| STP rate | 50.0% | 50.0% |
| False auto-posts | 0 | 0 |
| Evidence coverage | 79.9% | 79.9% |
| Duplicate recall | 100.0% | 100.0% |
| Processing failures | 0 | 0 |
| Field error among auto-posted | 0.0% | 0.0% |
| Model p50 / p95 ms | 6293 / 7693 | 6722 / 8340 |
| End-to-end p50 / p95 ms | 6310 / 7704 | 6753 / 8368 |
| Traces recorded | 30 | 30 |
| Actual API usage (USD) | $0.0184 | $0.0148 |
| Docs with usage / without | 30 / 0 | 30 / 0 |
| Cost per doc | $0.0006 | $0.0005 |
| Cost per 1,000 docs | $0.6139 | $0.4927 |

**Failed in A, passed in B** (1): D01
**Passed in A, failed in B** (1): D02

These lists are outcome changes only. They do not attribute a change to any code change; with a non-deterministic model, a single rerun can pass or fail by chance.

Bucket counts (A -> B):

- field_wrong:bank_swift: 2 -> 1
- field_wrong:po_reference: 0 -> 1
- route:review->hold_bank: 2 -> 1

## Interpretation note (added by hand, 2026-11-30)

- Change under test: rules-v2 (bank identifiers checked against PDF source text) + PDFium thread-safety lock.
  Prompt extract-v1 (943c60ee67849c97), model, thresholds, dataset and labels v1.1 unchanged.
- **The new rule did not fire in either run** (no BANK_DETAILS_MISSING / BANK_TEXT_MISMATCH): the model omitted
  or misread no printed bank identifier on a PDF. Every outcome difference below is model run-to-run variation,
  not an effect of the rule.
  - D01 (noisy scan image): baseline SWIFT TEJ0PTPL XXX (false hold) -> this run correct (review). Variation.
  - D02 (low-contrast image): PO read as PO-785389 instead of PO-758389 in this run; route still correct (review)
    and the transposition was caught by the existing PO_UNKNOWN control.
  - H08: SWIFT FJCUNOKXXX (dropped K) in both runs; false bank hold in both. Open model-quality issue.
- Wrong auto-posts 0 in both. Earlier crashed run 20261130T060000Z excluded (see its RUN_NOTE.md).
