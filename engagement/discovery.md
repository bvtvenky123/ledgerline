# Discovery (planned questions and working assumptions)

No discovery sessions took place; this is the plan for a real engagement.

## Questions
- **AP Manager:** Which exceptions take the most time today? What is the current duplicate-payment rate, and how
  is it found? Which countries and languages dominate volume?
- **Clerks:** Walk me through the last 10 invoices you handled. Where did you have to look something up?
- **Internal Audit:** What evidence do you need to accept a machine-posted invoice? Who may release a bank-change
  hold, and how is it verified?
- **IT/ERP:** How are postings made today (API, file import, RPA)? Is there an idempotency key or a
  duplicate check in the ERP?
- **CFO:** Is success measured as cost per invoice, cycle time, or avoided losses?

## Assumptions to test
- Most volume is from repeat vendors with POs, so straight-through processing is realistic for that share.
- Bank-detail changes are rare but high-risk, and always need out-of-band verification.
- Scanned invoices are a significant share, which limits straight-through processing without OCR.

## Risks
- **Payment fraud via changed bank details.** Mitigated by an unreleasable hold plus the source-text check.
- **Duplicate payments.** Exact and suspected duplicate checks plus idempotent posting.
- **Prompt injection in documents.** Document text is treated as data, flagged, and cannot override controls.
- **Audit acceptance.** Mitigated by evidence on every posted field, versioned prompts, rules and labels, and
  traces.
