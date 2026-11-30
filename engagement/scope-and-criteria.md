# Pilot scope and acceptance criteria

## In scope for a pilot
Single-page invoices from known vendors; extraction, controls, review UI, and simulated posting first.
Real posting would come only after Internal Audit sign-off.

## Acceptance criteria and current evidence

| Criterion | Pilot threshold (course target) | This demo (synthetic) |
|---|---|---|
| Straight-through rate | ≥ 70% | 50% development (15/30), 60% held-out (12/20) on an exception-heavy dataset: **not met** |
| Field error among auto-posted | < 1% | 0 errors among 15 auto-posted development docs and 12 held-out docs: too small to establish < 1% |
| Wrong auto-posts | 0 tolerated | 0 in every development run and in the held-out run |
| Seeded duplicates caught | ≥ 95% | Development 1 of 1; held-out 2 of 2 flagged (1 of 2 routed as expected): **unmeasurable** at this size |
| Traceability | Every posted field has evidence and a model version | Enforced for auto-post (verified PDF evidence; model ID and prompt hash recorded) |
| Exception handling time | < 60 s per document | **Unmeasured** (timer exists; no timed sessions) |
| Held-out confirmation | Reported once, untuned | Run once on the frozen version: 19/20 routed correctly, 0 wrong auto-posts, 12/20 auto-posted |

A real pilot needs real invoices, a larger labelled sample, several reviewers with measured agreement, and timed
clerk sessions.
