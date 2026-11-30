# Deployment, reliability and rollback plan

## Today (demo)
- One free Render Docker service in **replay-only** mode: no model keys, simulated ERP, ephemeral SQLite.
- Deploys automatically on push to `main`. Health check: `/api/health`.

## Pilot rollout (proposed)
1. **Shadow mode, 2–4 weeks.** The system processes real invoices in parallel; clerks keep posting manually.
   Compare fields and routes daily.
2. **Assisted mode.** Clerks review every document with the system's fields pre-filled. Measure handling time.
3. **Limited straight-through.** Only PDFs from known vendors with POs, under a value limit. Audit samples weekly.
4. **Expand** by vendor or country only when error and exception metrics stay within thresholds.

## Reliability
- One bounded model call per document, with a timeout, at most one retry and a token cap.
- A failure produces a visible error record, never a silent drop.
- Spend ledger with a hard ceiling; replay fallback when the budget is exhausted.
- Every prompt, rules set, label set and evaluation run is versioned and hashed; the frozen evaluation is tagged.
- Traces per document (Langfuse) when keys are configured.

## Rollback
- **Demo:** Render dashboard → Events → previous deploy → Rollback, or `git revert` and push.
- **Pilot:** a feature flag returns to "assisted mode only" (no straight-through), and the prompt or rules version
  can be pinned to the last good one. Postings are idempotent, so reprocessing cannot double-post.
