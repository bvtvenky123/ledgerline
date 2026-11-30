# ADR 0004: Simulated ERP posting is idempotent and transactional

Status: accepted (2026-11-29).

## Decision
- Posting is **simulated** (SQLite table `erp_postings`, `simulated=1`). It is labelled as such in the UI, and
  no payment action exists.
- The idempotency key is a hash of vendor ID, invoice number, total and currency. It has a unique index and is
  checked inside one transaction.
  - A repeat post for the same document, or for the same key, returns the existing entry and creates nothing.
  - A concurrent insert that hits the unique constraint also returns the existing row.
- The original extraction, human corrections and every review action (including refused ones) are stored
  separately and never overwritten.

## Consequences
- Double-clicks, retries and re-uploads of the same invoice cannot create a second posting (covered by tests).
- SQLite on a local disk, or on Render's ephemeral filesystem, is **not durable**. A restart on Render loses demo
  state. Resetting the demo is an explicit `POST /api/reset` with `{"confirm": true}`.
