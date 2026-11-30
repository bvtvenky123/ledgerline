# Pilot scope and acceptance criteria

## In scope for a pilot
Single-page invoices from known vendors; extraction, controls, review UI, and simulated posting first.
Real posting would come only after Internal Audit sign-off.

## Acceptance criteria and current evidence

| Criterion | Pilot threshold (course target) | This demo (synthetic) |
|---|---|---|
| Straight-through rate | ≥ 70% | 50% (15/30 development) on an exception-heavy dataset: **not met** |
| Field error among auto-posted | < 1% | 0 errors among 15 auto-posted development docs: too small to establish < 1% |
| Wrong auto-posts | 0 tolerated | 0 in every development run |
| Seeded duplicates caught | ≥ 95% | 1 of 1: **unmeasurable** at this size |
| Traceability | Every posted field has evidence and a model version | Enforced for auto-post (verified PDF evidence; model ID and prompt hash recorded) |
| Exception handling time | < 60 s per document | **Unmeasured** (timer exists; no timed sessions) |
| Held-out confirmation | Reported once, untuned | **PENDING** |

A real pilot needs real invoices, a larger labelled sample, several reviewers with measured agreement, and timed
clerk sessions.
