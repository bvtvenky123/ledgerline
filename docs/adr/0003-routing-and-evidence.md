# ADR 0003: Code decides routing; evidence gates auto-posting

Status: accepted (2026-11-29); extended by [ADR 0006](0006-bank-identifiers-checked-against-pdf-text.md).

## Decision
- The model only extracts. Code produces findings with a severity (`review`, `block`, `hold`), and the route
  follows a fixed priority:
  **error > hold_bank > duplicate > review (any block/review finding) > auto_post.**
- What the controls cover:
  - required fields and dates;
  - line-item and total arithmetic;
  - vendor match (RapidFuzz, configurable threshold);
  - PO existence, vendor and remaining amount;
  - exact and suspected duplicates (legitimate lookalikes are suspected, not exact);
  - bank details versus the vendor master;
  - instruction-like text in the document;
  - an uncalibrated model-confidence floor.
- Any bank-detail change produces `BANK_CHANGED` → `hold_bank`, which **cannot be released in this demo**.
- Auto-posting requires every required field to have verified evidence.
- A human approval is refused while any block or hold finding remains, whatever note is given.
  - Corrections are saved separately from the original extraction and revalidated before posting.
  - Approving a `review` document requires a note.

## Consequences
- Wrong auto-posts on the development set: 0 in every run. The cost is a 50% straight-through rate on an
  exception-heavy dataset.
- Thresholds are conservative defaults and are not statistically calibrated.
