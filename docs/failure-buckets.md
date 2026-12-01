# Success criteria, failure buckets and the targeted change

This is the experiment story behind the README: business success criteria → measured baseline → failure buckets
→ prioritised problem → targeted change → before/after evidence → held-out validation → limitations.
Numbers come from the saved runs listed in the [evaluation report](evaluation-results.md#traceability-index).

**Evidence types:**
- **Measured:** real model runs on synthetic invoices.
- **Controlled:** mocked model output fed through the real rules.
- **Retrospective:** analysis written after the fact; labelled where it appears.

## 1. Pilot success criteria vs. results

These are the course pilot targets, not results. Development = 30 cases (run `…060412Z_dev_dev-rules-v2-clean`);
held-out = 20 cases (run `…181930Z_heldout_final-heldout`).

| Criterion | Target | What was measured | Verdict |
|---|---|---|---|
| Straight-through processing | ≥ 70% | Development 15/30 (50%); held-out 12/20 (60%) | **Not met** on this exception-heavy synthetic set |
| Field error rate | < 1% | Development 2 wrong of 320 scored fields (0.6%); held-out 1 of 216 (0.5%); 0 errors among auto-posted documents in both | **Observed below 1%, not established.** Samples are far too small to show < 1% |
| Every posted field traceable to source region and model version | All posted fields | Each result stores the model ID and prompt hash. Each evidence record stores the field, quote, page, normalised bounding box, status and method. On PDFs, quotes are located in the PDF text layer. Auto-posting requires **required-field** evidence to be verified (5 fields), not every posted field. Evidence boxes matched the labelled region for 98.3% (development) and 95.3% (held-out) of verified required fields | **Partially supported.** Region-level evidence is enforced for required fields on PDFs only; other posted fields (e.g. line items, tax) are recorded where available but not gated; images are never region-verified |
| Seeded duplicate detection | ≥ 95% | All three seeded duplicates were detected across development and held-out sets:<ul><li>X03: exact duplicate, `duplicate` route (development);</li><li>X04: suspected duplicate, `review` route (held-out);</li><li>D04: exact duplicate detected, but routed to a bank hold because of a SWIFT misread (held-out).</li></ul>Detection is distinct from routing. | **Detected 3/3, but the sample is too small to establish reliable 95% recall** |
| Human exception handling | < 60 s per document | The review UI times open-to-decision separately from model latency, but no timed human review sessions were recorded. Model latency p50 is about 7 s; that is machine time, not human handling time | **Unmeasured** |

## 2. Failure buckets

Counts are per run, out of that run's documents. Repeated runs of the same case are **not** independent documents.
**Observed** = seen in real model runs. **Found by test** = a gap exposed by targeted mocked tests or review, not
seen in a real run.

| Bucket | Cases and run (count / denominator) | Origin | Business impact | Priority | Action | Before → after | Remaining limitation |
|---|---|---|---|---|---|---|---|
| **Extraction: SWIFT misread on scanned images** | Development baseline: H08, D01 (2/30; 6 images). Prompt v2: H08, H04 (2/30). Clean rules-v2: H08 (1/30). Held-out: D04 (1/20; 3 images). Sample-5 baseline: H04 (1/5). Crashed run `…060000Z` (excluded from comparisons): H08, D01 (2/30). Repeated cases are the same documents, so these counts are not added together | Observed | False bank hold: no money moves, but extra review. On D04 it replaced the correct `duplicate` route | High for workload, low for payment risk | **Prompt experiment extract-v2** (one change). No net improvement, so extract-v1 is kept | False holds 2 → 2 (D01 fixed, H04 broke) | Open. H08's vendor code misread in every development run and again on held-out D04. Needs OCR or a second independent read |
| **Extraction: PO digit transposition** | Clean rules-v2: D02 (1/30) | Observed (once) | Caught by `PO_UNKNOWN`, routed to review; route still correct | Low | Deferred | Not present in the other development runs | Image reading of digits |
| **Controls: omitted or contradicting printed bank identifiers** | rules-v1: X02 and H02 with mocked omissions auto-posted | Found by test (0 occurrences in 4 development runs and the held-out run) | **Unsafe auto-post**, including a changed bank account (X02) | **Highest**: payment risk | **rules-v2**: an independent PDF-text check (ADR 0006) | See section 4: 3/8 designed scenarios auto-posted → 0/8 (not a production error rate) | PDF text layer only; IBAN/SWIFT only; layouts not exhaustive; images not covered |
| **Controls: unknown-vendor PO ownership and duplicate checks** | E05 (1/30 in every development run): its PO belongs to V002 but went unflagged | Found in review (judge calibration) | Route unaffected (`VENDOR_UNKNOWN` already blocks it), but the reviewer is not told about a PO from another vendor | Medium | Deferred (pipeline frozen) | — | Gap documented; fix needs a rules version change |
| **False positive: ordinary bank-change wording flagged as injection** | X02 (1/30 in every development run) | Observed | No route change (the bank hold wins), but a misleading audit label | Low | Deferred; documented | — | `INJECTION_TEXT` mixes explicit patterns with model-flagged "suspicious" phrases |
| **Runtime: cold-start telemetry race** | Sample-5 baseline: H02 processing failure (1/5); H02 and X02 missing root traces (2/5) | Observed | Lost document result; incomplete audit trace | High | Fixed (`37876e5`): thread-safe init, warm-up, per-document context. Langfuse race reproduced 7/7; httpx race suspected | 1 failure → 0; traces 3/5 → 5/5; later runs 30/30, 30/30, 20/20 | The httpx part was not independently reproduced |
| **Runtime: PDFium heap corruption** | Run `…060000Z_dev_dev-rules-v2`: crash at exit after 30/30 calls ($0.0184); run `…055930Z…_ABORTED`: exit before any call ($0) | Observed | Run lost; risk to any concurrent PDF processing | High | Fixed (`47095c2`): process-wide lock | Stress probe crashed 3/3 → clean 3/3; regression test | Earlier clean runs used the same code path; not known to be affected |
| **Evaluation: judge-v1 missing inputs** | judge-v1, 30/30 outputs | Found in review | Judge could not check PO or "all checks passed" claims | High (for evaluation) | Superseded by **judge-v2** (reference data + policy) | — | — |
| **Evaluation: judge-v2 errors** | 4/30 outputs: H04, H08 (invented arithmetic errors), A01 (score contradicts own rationale), E05 (misread route priority) | Observed in calibration | An unchecked judge would report false issues | Medium | Documented; **judge not tuned or rerun** after the ratings | — | Judge not reliable without a human check |

## 3. What was prioritised, and why

**What actually happened (recorded in commits and run notes):**
1. The development baseline showed the SWIFT-on-images bucket as the only routing failure (2/30). One targeted
   change was chosen: prompt extract-v2.
2. Before that run, the handling of null bank fields was checked. A mocked test showed X02 auto-posted when the
   model returned no bank identifiers. This was reported separately rather than mixed into the prompt experiment.
3. The prompt experiment showed no net improvement. The control gap was then fixed as a separate, versioned rule
   change (rules-v2, [ADR 0006](adr/0006-bank-identifiers-checked-against-pdf-text.md)).

**Why the control gap came first (retrospective analysis, written for this document):**
- A false bank hold costs a reviewer's time; nothing is paid.
- An omitted bank identifier under rules-v1 could auto-post a changed bank account, which is the payment-fraud
  scenario the system exists to stop.
- One failure mode is unsafe, the other is only inefficient.
- The repository records the decision and the gap at the time (ADR 0006 context, commit `f766e39`). This
  comparison of consequences is written after the fact.

## 4. The control change: success definition and evidence

**Success definition for rules-v2:**
1. A PDF whose printed bank identifiers are omitted or contradicted in the extraction cannot auto-post.
2. A review note alone cannot clear that block.
3. Genuine bank changes remain on hold.
4. Legitimate PDFs without printed bank details, and image documents, keep their behaviour.

**Controlled comparison: same invoices, same mocked model output, rules-v1 vs rules-v2.**
- Evidence: [`evals/controlled/bank_control_v1_vs_v2.jsonl`](../evals/controlled/bank_control_v1_vs_v2.jsonl).
- Produced by [`scripts/compare_bank_control.py`](../scripts/compare_bank_control.py) against commit `61fd14f`
  (rules-v1) and tag `eval-freeze-1` (rules-v2).
- The rules-v1 outcome was first observed during development but not saved then. This file is a **retrospective
  reproduction** (2026-12-01) from the versioned code: no model call, mocked output.

| Scenario (mocked model output) | rules-v1 | rules-v2 |
|---|---|---|
| X02 changed bank account, complete extraction | hold_bank | hold_bank |
| X02, model omits IBAN and SWIFT | **auto_post** | review (`BANK_DETAILS_MISSING`) |
| X02, model omits IBAN only | hold_bank | hold_bank (+ `BANK_DETAILS_MISSING`) |
| X02, model omits SWIFT only | hold_bank | hold_bank (+ `BANK_DETAILS_MISSING`) |
| X02, model returns vendor-master identifiers instead of the printed ones | **auto_post** | review (`BANK_TEXT_MISMATCH`) |
| H02 legitimate PDF, complete extraction | auto_post | auto_post |
| H02, model omits SWIFT | **auto_post** | review (`BANK_DETAILS_MISSING`) |
| H03 legitimate PDF, no printed bank details | auto_post | auto_post |

**What each version does:**
- rules-v1 allowed simulated auto-posting in 3 of 8 scenarios, despite omitted or contradictory printed bank
  details.
  - In the worst one (X02), the extraction returned the vendor-master identifiers while the document printed
    different ones, so the bank change went unnoticed.
  - No payment happened: posting is simulated, and these are designed mocked scenarios.
- rules-v2 blocks all three.
- **Check of unchanged behaviour:** with golden (human-reviewed) values as mocked output, both versions route all
  30 development cases to their labelled route, and no route differs between them
  ([`oracle_dev_routes_v1_vs_v2.jsonl`](../evals/controlled/oracle_dev_routes_v1_vs_v2.jsonl)).

**Committed regression tests (mocked)** in [`tests/test_bank_details_rule.py`](../tests/test_bank_details_rule.py)
support each success criterion:

| Criterion | Tests |
|---|---|
| 1. Omitted or contradicting identifiers block auto-post | `test_x02_identifiers_omitted_blocks_instead_of_auto_post`, `test_legit_pdf_partial_or_full_omission_blocks_auto_post`, `test_values_copied_from_vendor_master_do_not_pass` |
| 2. A note cannot bypass it | `test_generic_review_note_is_not_bank_verification` (API returns 409) |
| 3. Genuine bank changes stay held | `test_x02_partial_omission_keeps_bank_change_hold`, `test_entering_printed_identifier_clears_block_and_reapplies_master_check` |
| 4. Legitimate behaviour kept | `test_legit_pdf_without_bank_details_keeps_existing_policy`, `test_image_documents_unchanged_rule_does_not_apply` |

**This is controlled evidence about the rules.** It does not show better real-model extraction. In real runs the
new findings fired **0 times** (development and held-out).

## 5. Measured runs side by side: unchanged and worse metrics included

| Metric | Development baseline (extract-v1, rules-v1) | Prompt experiment (extract-v2) | Clean rules-v2 (extract-v1) | Held-out (frozen) |
|---|---|---|---|---|
| Documents | 30 | 30 | 30 | 20 |
| Routing correct | 28/30 | 28/30 | 29/30 | 19/20 |
| Field error rate (wrong fields) | 0.6% (2) | 0.6% (2) | 0.6% (2) | 0.5% (1) |
| Straight-through | 15/30 | 15/30 | 15/30 | 12/20 |
| Wrong auto-posts | 0 | 0 | 0 | 0 |
| False bank holds | 2 (H08, D01) | 2 (H08, H04) | 1 (H08) | 1 (D04) |
| New rules-v2 findings fired | n/a | n/a | 0 | 0 |
| Model latency p50 / p95 | 6.3 / 7.7 s | 5.9 / 7.9 s | 6.7 / 8.3 s | 7.1 / 9.4 s |
| Actual API cost (per 1,000 docs, estimate) | $0.0184 ($0.61) | $0.0185 ($0.62) | $0.0148 ($0.49) | $0.0125 ($0.63) |

How to read this table:
- The rise from 28/30 to 29/30 is **model variation**, not rules-v2: the rule never fired.
  - D01 improved because its SWIFT was read correctly that time.
  - D02 introduced a new PO transcription error in the same run; it was caught, so routing was unaffected.
- Field error, straight-through and wrong auto-posts did not change.
- Latency was higher in the later runs. Cost varied with reasoning tokens.
