# Interview map

Where to point for each topic.

| Topic | Talking point | Artifact |
|---|---|---|
| Scope | One bounded pipeline; explicit exclusions; a simulated customer, not a real one | [engagement/brief.md](../engagement/brief.md), [ADR 0001](adr/0001-bounded-pipeline-not-agent.md) |
| Architecture | One extraction call; code-enforced controls; evidence gates auto-post | [README](../README.md#architecture), [ADR 0002](adr/0002-vision-model-not-separate-ocr.md), [ADR 0003](adr/0003-routing-and-evidence.md) |
| Reliability | Idempotent posting; refusals on holds and blocks; two concurrency bugs reproduced and fixed with regression tests | [ADR 0004](adr/0004-idempotent-simulated-posting.md), [runbook](runbook.md#incidents-seen-during-the-project), `tests/` |
| Experiment story | Criteria → buckets → prioritised gap → controlled v1/v2 evidence → held-out | [failure-buckets.md](failure-buckets.md) |
| Evaluation honesty | A prompt experiment with no net gain, kept and reported; a rule change not credited for a variation-driven score change; held-out run once on a tagged freeze and reported as-is | [evaluation-results.md](evaluation-results.md) |
| Security | Document text as untrusted data; injection flagged; no secrets in the image or repo; public demo has no keys | [ADR 0006](adr/0006-bank-identifiers-checked-against-pdf-text.md), `tests/test_separation_and_secrets.py` |
| Cost | Actual usage × pricing snapshot; $0.49 per 1,000 docs; a $2 ledger ceiling; judge cost separate | [README](../README.md#cost-and-latency) |
| Rollout | Shadow, then assisted, then limited straight-through; rollback paths | [engagement/deployment-plan.md](../engagement/deployment-plan.md) |
| Production gap | Render replay demo versus the proposed AWS design | [ADR 0005](adr/0005-render-demo-vs-aws-production.md) |
| Human in the loop | Blind label review with provenance; judge compared with AI-assisted human ratings, kept separate | `evals/golden/LABELS_FROZEN_v1.1.json`, [runbook](runbook.md#human-review-steps) |

Likely hard questions:
- **"Is 99.4% real?"** On 30 synthetic invoices with one reviewer, no. It is a measurement of this dataset.
- **"Why only 50% straight-through?"** The dataset is exception-heavy by design, images never auto-post, and
  false bank holds come from image misreads.
- **"What would you do next?"** OCR or a second read for images (the D04 and H08 failure), a PO-ownership check
  for unknown vendors (E05), and a shadow pilot on real invoices.
- **"Can the LLM judge replace reviewers?"** Not yet. Against AI-assisted human ratings it agreed on most
  outputs, but 4 of 5 disagreements were judge errors, including invented arithmetic errors.
