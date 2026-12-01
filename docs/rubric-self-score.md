# Self-score and Week 1 deliverables

## Rubric gaps (stated, not filled in)

- **Dimensions:** the four below come from the project brief: real problem, reliability evidence, clarity of
  story, code quality. The official rubric document, with its level descriptors for scores 1–4, is **not
  available in this repository**.
- **Scale:** the scores use the required 1–4 scale. Each level is my reading (1 = missing, 2 = partial,
  3 = solid with known gaps, 4 = strong), not the official descriptor.
- **Confirm with Aki:** that these are the official dimensions, and the meaning of each level.

## Self-score (1–4)

| Dimension | Score | Evidence | Why not higher |
|---|---|---|---|
| Real problem | 2 | A plausible AP problem with stakeholders and measurable pilot targets ([brief](../engagement/brief.md), [criteria](failure-buckets.md#1-pilot-success-criteria-vs-results)) | Fictional customer, synthetic invoices, no real discovery or users |
| Reliability evidence | 3 | Each item is backed by saved evidence: <ul><li>held-out 19/20 on a tagged freeze, run once;</li><li>0 wrong auto-posts in every measured run;</li><li>controlled v1/v2 comparison for the bank control;</li><li>failures kept, including the crashed run;</li><li>versioned and hashed labels, prompts and runs;</li><li>Langfuse checks saved.</li></ul> | Small synthetic samples; one ChatGPT-assisted non-specialist reviewer; judge not reliable; pilot targets unmet or unmeasured |
| Clarity of story | 3 | One measured headline; criteria → buckets → change → before/after → held-out → limitations ([failure-buckets.md](failure-buckets.md)); null and negative results kept | [Walkthrough video](https://www.youtube.com/watch?v=1b-kVlEpLpk) recorded; the story has two changes (prompt, then control), which takes care to tell briefly |
| Code quality | 3 | Small bounded pipeline, typed schemas, `Decimal` money, deterministic controls, transactional idempotency, freeze guard on held-out runs, 95 tests | No CI; Docker tested only through Render; the unknown-vendor PO gap is still in the frozen code |

## Week 1 deliverables check

| Deliverable | Status | Where |
|---|---|---|
| Accessible repository | Done | https://github.com/bvtvenky123/ledgerline (public) |
| Clean-checkout setup and one-command five-input run | Done (Windows, replay; also hash-checked from a clean clone) | [README quickstart](../README.md#quickstart), `scripts/run_samples.py` |
| Five schema-valid outputs | Done | [examples/sample5/replay/](../examples/sample5/replay/) (re-validated against `PipelineResult` when written) |
| Visible failures | Done | `failures.jsonl` per run; `error` route in the UI; [failure buckets](failure-buckets.md) |
| Central configuration | Done | [`app/config.py`](../app/config.py) |
| Versioned prompt | Done | [`app/extract.py`](../app/extract.py): `extract-v1` / `extract-v2` with hashes; each run saves `prompt.txt` |
| Architecture decision with rejected alternative | Done | [ADR 0001](adr/0001-bounded-pipeline-not-agent.md) (pipeline vs agent), plus ADRs 0002–0006 |
| Role-track artifact | **Unclear: definition not available here** | For a forward-deployed-engineer track, the closest artifact is the [engagement pack](../engagement/). Confirm with Aki what is expected |
| Self-score with reasoning | Done | This page (subject to the rubric gaps above) |
