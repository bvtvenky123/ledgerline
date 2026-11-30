# ADR 0001: A bounded pipeline, not an autonomous agent

Status: accepted (2026-11-29). Simulated engagement, synthetic data.

## Context
Accounts payable needs the same steps for every invoice: read the fields, check them, decide where the invoice goes.
The risk that matters is paying money wrongly, so the system must be predictable, auditable and cheap per document.

## Decision
One fixed pipeline per document: file validation → **one** structured-extraction call → deterministic validation
→ vendor, PO and duplicate checks → routing (auto-post, review, bank hold, duplicate, error) → human review or
simulated ERP posting. The only other model call is an optional, offline LLM judge used for evaluation.

## Why not an agent loop
- The control flow is known in advance. An agent choosing its next step adds variance without adding capability.
- Each document costs one bounded call (a token cap, at most one retry), so cost and latency can be estimated
  before a run.
- Payment controls (bank changes, duplicates, arithmetic) are code, so the model cannot argue its way past them.
  That matters because document text is untrusted and some test invoices contain injected instructions.
- Every step is a span in one trace, which is easier for Internal Audit to follow than a free-form transcript.

## Consequences
- Something the pipeline cannot resolve goes to a person instead of being "figured out" by the model.
- Adding a capability means adding a step deliberately, not prompting for it.
