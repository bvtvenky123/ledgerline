# Brief

## Persona and stakeholders (fictional)
- **User:** an AP clerk at Cargoway (logistics, 14 countries). There are 12 clerks handling about 20,000 invoices
  and receipts a month.
- **Champion:** AP Manager. **Blocker:** Internal Audit. **Sponsor:** CFO.

## Current workflow (assumed)
Invoices arrive as PDFs and scans. A clerk keys the header fields and lines into the ERP, matches the PO, checks
the vendor and bank details, and posts. Duplicates and changed bank accounts are the costly failures.

## Inputs and outputs
- **Input:** one single-page invoice (PDF, PNG or JPEG), plus vendor master, purchase orders and prior invoices.
- **Output:** structured fields with evidence, findings, a route (auto-post, review, bank hold, duplicate, error),
  and a simulated ERP entry or a human decision with an audit trail.

## Course pilot targets (targets, not results)
- At least 70% straight-through processing with under 1% field error.
- Every posted field traceable to document evidence and model version.
- Catch 95% of seeded duplicates.
- Exception handling under 60 seconds per document.

What this demo measures against each one is in
[evaluation-results.md](../docs/evaluation-results.md#course-pilot-targets-what-this-demo-can-and-cannot-show).

## Explicit exclusions
AWS, email ingestion, a production ERP, real payments, separate OCR infrastructure, enterprise authentication,
multi-user RBAC and full dual-approval workflows. These are documented as future production work in
[ADR 0005](../docs/adr/0005-render-demo-vs-aws-production.md).
