# Rubric self-score

> **Flag:** the course brief names four dimensions (real problem, reliability evidence, clarity of story, code
> quality) but this repository has no official scale, weights or level descriptions for them. The 1–5 scale
> below is the author's own. It is not the course's rubric and should be re-scored against the official one
> when it is available.

| Dimension | Self-score (own 1–5 scale) | Evidence | What would raise it |
|---|---|---|---|
| Real problem | 3 | A plausible AP problem with defined stakeholders and pilot targets, but a **fictional** customer and **synthetic** data; no real discovery or users | Real invoices and real user sessions |
| Reliability evidence | 3 | 0 wrong auto-posts in every development run and in the held-out run (19/20 routed correctly, run once on a tagged freeze); 95 tests (mocked where a model is involved); concurrency bugs reproduced and fixed; versioned, hashed runs and labels. LLM judge compared with AI-assisted human ratings (4 of 5 disagreements were judge errors; not reliable alone); one non-specialist reviewer; n=30 + 20 | Independent multi-rater calibration, larger labels, real invoices |
| Clarity of story | 4 | One-line result, clear separation of measured, pending and unmeasured; experiments reported including the null result | Video walkthrough (pending) |
| Code quality | 4 | A small bounded pipeline, typed schemas, `Decimal` money, deterministic controls, transactional idempotency, a freeze guard on held-out runs. The Docker build is tested only by Render | CI pipeline, a locally tested Docker build |

These scores are a self-assessment, not an external review.
