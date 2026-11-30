# ADR 0006: Check bank identifiers against the PDF's own text (rules-v2)

Status: accepted (2026-11-30). Simulated engagement, synthetic data.

## Context

In rules-v1 the bank-change control (BANK_CHANGED, an unreleasable hold) ran only when the model returned an
IBAN or SWIFT/BIC. A mocked control test showed the gap: X02 (a changed bank account on a born-digital PDF)
auto-posted when both identifiers were omitted from the extraction, and a legitimate PDF auto-posted with one or
both omitted. Bank details were the model's word alone.

No model run so far has actually omitted a printed bank identifier (dev runs 20261130T051145Z,
20261130T052016Z, 20261130T060412Z). The change closes a control gap; it is not a measured accuracy improvement.

## Decision

For PDFs with a text layer, code reads the source text independently of the model (`app/bankdetect.py`):

- IBAN: an `IBAN` label, or an unlabelled IBAN-shaped string with a valid mod-97 checksum.
- SWIFT/BIC: a `SWIFT` or `BIC` label; value parsed when it has the 8/11-character BIC shape.
- A label with no parseable value still counts as printed.

New findings (both `block`, not overridable by a review note):

- `BANK_DETAILS_MISSING`: an identifier printed in the text is absent from the extraction. Applies to partial
  omissions (IBAN or SWIFT/BIC), not only when both are missing.
- `BANK_TEXT_MISMATCH`: an extracted identifier differs from the one printed in the text.

Clearing them requires bank verification by the reviewer: entering the identifier exactly as printed. This is
saved as a correction and revalidated, so a genuinely changed account becomes the existing unreleasable
BANK_CHANGED hold. The system never fills identifiers from vendor master data. Identifiers copied from the master
when the document shows different ones produce BANK_TEXT_MISMATCH. PDFs without bank details and image uploads
keep their existing policy.

## Limits (what this does not cover)

- **No text layer, no check.** Scanned or image-only PDFs and PNG/JPEG uploads are not covered. They never
  auto-post because their evidence is unverified, but a reviewer can still approve them with a note. On images,
  empty bank fields are not detected.
- **Layout and wording.** Detection was tested only on the synthetic generator's single label style (`IBAN: ...`,
  `SWIFT/BIC: ...`) plus unit tests of a few other phrasings. It can miss labels split from values across lines
  or columns, other languages (e.g. "Kontonummer", "NRB"), unusual wording, or text drawn as outlines. It does not
  cover every possible layout.
- **Identifier types.** Only IBAN and SWIFT/BIC. Domestic account numbers, sort codes, ABA routing numbers and
  CLABE are not detected, and the extraction schema has no fields for them.
- **Text layer vs visible page.** Hidden text is part of the text layer, so a hidden identifier also triggers
  the check. This errs towards review, but the visible and hidden content can disagree.
- **Mod-97 is a format check**, not proof that an account exists or belongs to the vendor. Out-of-band
  verification with the vendor remains the control for real bank changes.

## Consequences

- Auto-posting a born-digital PDF now requires the extracted IBAN/BIC to be present and to match the document
  text, in addition to matching the vendor master.
- Unchanged on the dev set: with golden (mocked) inputs, all 30 dev cases route as before, and the parsed values
  equal the printed identifiers on every dev PDF.
- Tests: `tests/test_bank_details_rule.py` (mocked control tests).
