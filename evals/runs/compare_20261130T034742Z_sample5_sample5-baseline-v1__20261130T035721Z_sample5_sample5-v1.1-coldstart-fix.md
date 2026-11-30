# Compare 20261130T034742Z_sample5_sample5-baseline-v1 -> 20261130T035721Z_sample5_sample5-v1.1-coldstart-fix

Common cases: 5

| Metric | A | B |
|---|---|---|
| Cases fully correct (route + all fields) | 3 | 5 |
| Field F1 | 86.3% | 100.0% |
| Field error rate | 22.8% | 0.0% |
| Routing accuracy | 60.0% | 100.0% |
| STP rate | 0.0% | 20.0% |
| False auto-posts | 0 | 0 |
| Evidence coverage | 75.0% | 80.0% |
| Duplicate recall | N/A | N/A |
| Processing failures | 1 | 0 |
| Field error among auto-posted | N/A | 0.0% |
| Model p50 / p95 ms | 6461 / 7017 | 5696 / 7538 |
| End-to-end p50 / p95 ms | 6481 / 7575 | 5717 / 7562 |
| Traces recorded | 3 | 5 |
| Actual API usage (USD) | $0.0025 | $0.0024 |
| Docs with usage / without | 4 / 1 | 5 / 0 |
| Cost per doc | $0.0006 | $0.0005 |
| Cost per 1,000 docs | $0.6225 | $0.4749 |

**Failed in A, passed in B** (2):
- H02: processing failure in A (no model call); passed in B after the cold-start fix.
- H04: passed on rerun; extraction issue remains open (not fixed by this change).

**Passed in A, failed in B** (0): -

Bucket counts (A -> B):

- field_wrong:bank_swift: 1 -> 0
- processing_failure: 1 -> 0
- route:review->hold_bank: 1 -> 0

## Interpretation note (added by hand, 2026-11-30; corrected same day)

- The only code change between A and B is the telemetry/thread cold-start fix (thread-safe Langfuse init,
  main-thread warm-up, fresh context per document) plus reporting changes. Prompt, rules, thresholds and
  golden answers are unchanged (same prompt hash 943c60ee67849c97, same labels hash).
- **Two causes, different strength of evidence:**
  - *Langfuse init race - reproduced.* The old client() marked init done before the client existed; a
    concurrent cold worker got no client, so its root span was never created (X02's orphan spans; H02's
    missing trace). Reproduced in 7/7 isolated trials; the regression test fails on the old logic.
  - *httpx import race - suspected, not reproduced independently.* H02's error ("partially initialized
    module 'httpx' ... no attribute 'Timeout'") is consistent with openai 3.60 reading sys.modules['httpx']
    while langfuse was importing it in another worker (langfuse is the only importer of httpx here), but
    6 targeted reproduction attempts did not trigger it. The fix (import httpx and build the client on the
    main thread before workers start) removes the window either way; the regression test exercises the
    path but cannot prove the race occurred.
- **H02:** failed before any model call in A; passed in B after the fix.
- **H04: passed on rerun; extraction issue remains open.** Not fixed by this change. In A the model misread
  SWIFT LUMNSGSGXXX as LUMNSGSXXX (image input), causing a false bank hold; in B the same prompt read it
  correctly. One rerun of a non-deterministic model; no improvement is claimed.
- The F1 / routing deltas above are driven by these two cases and are not a model-quality improvement.
- n=5, generated labels PENDING HUMAN REVIEW. Not evidence of production accuracy.
