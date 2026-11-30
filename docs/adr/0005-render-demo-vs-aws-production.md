# ADR 0005: Render replay demo now; AWS production design deferred

Status: accepted (2026-11-30).

## What runs today (Render)
Deployed at https://ledgerline-hc1f.onrender.com.

- **One** free Docker web service on Render: FastAPI serving the statically exported Next.js UI, with SQLite on
  ephemeral disk.
- **Replay only.** The service has no OpenAI or Langfuse keys, `LIVE_CALLS_ENABLED=false` and a budget of $0.
- Seeded invoices are processed with raw model outputs recorded from a real development run, and all checks are
  recomputed by current code. The UI labels the source run.
- Uploads of documents without a recorded output show as not processed. They are never answered with
  fabricated output.
- Evaluation labels, runs and review files are excluded from the image (`.dockerignore`).
- Free-plan limits:
  - the service sleeps after about 15 minutes idle, so the first request takes up to a minute;
  - the disk is ephemeral, so state is re-seeded on every start;
  - there is no SLA.

## Proposed production design (not built)
- Ingestion from email or SFTP into S3.
- Event-driven extraction workers (SQS + ECS/Lambda), with OCR (e.g. Textract) for images.
- Postgres (RDS) with point-in-time recovery for documents, findings, actions and postings.
- Real ERP integration behind an idempotent outbox.
- SSO with role-based access and dual approval for bank changes.
- Secrets in Secrets Manager; Langfuse or OpenTelemetry for traces, with retention rules.
- Per-tenant spend limits.

## Why the split
The demo's job is to show the pipeline, controls and evaluation honestly at near-zero cost. Durability, identity,
real integrations and scale are production concerns that this synthetic demo cannot validate.
