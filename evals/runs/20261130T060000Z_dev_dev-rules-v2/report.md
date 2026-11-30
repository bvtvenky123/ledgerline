# Run 20261130T060000Z_dev_dev-rules-v2

- Split: **dev** (30 cases) | labels v1.1 status: HUMAN_REVIEWED
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v2` | code `{'app_code_hash': 'c2f77a4a4d273248', 'git_commit': 'f766e39', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `7860588e29be5573`
- Started 2026-11-30T06:00:00.195651+00:00 | finished 2026-11-30T06:01:46.108746+00:00

Synthetic data; small sample. These numbers do not establish production accuracy.

## Headline

| Metric | Value |
|---|---|
| Field precision / recall / F1 | 99.4% / 99.4% / 99.4% |
| Field error rate (all) | 0.6% |
| Routing accuracy | 93.3% |
| Straight-through (auto-post) rate | 50.0% (15/30) |
| Field error among auto-posted | 0.0% |
| False auto-posts | 0 [] |
| Duplicate precision / recall | 100.0% / 100.0% (expected 1, flagged 1) |
| Expected-flag recall | 100.0% |
| Evidence coverage (required, verified) | 79.9%; PDF only 100.0% |
| Verified evidence in expected region | 98.3% |
| Line-item amount recall / precision | 100.0% / 100.0% |
| Processing failures / invalid schema | 0 / 0 |
| Model latency p50 / p95 | 6760 / 8006 ms |
| End-to-end pipeline latency p50 / p95 | 6778 / 8046 ms |
| Tokens in / out (mean) | 2443 / 913 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0184 / $0.0006 / $0.6119 (actual token usage x pricing snapshot) |
| Budget ledger charged this run (incl. kept reservations) | $0.0184 |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 3 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| ambiguous | 6 | 100.0% | 0.0% | 100.0% | 100.0% | 0 |
| difficult | 3 | 97.0% | 3.0% | 66.7% | 33.3% | 0 |
| edge | 6 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| happy | 12 | 99.2% | 0.8% | 91.7% | 66.7% | 0 |

## Per field

| Field | TP | Wrong | Missing | Extra | Accuracy |
|---|---|---|---|---|---|
| vendor_name | 30 | 0 | 0 | 0 | 100.0% |
| invoice_number | 29 | 0 | 0 | 0 | 100.0% |
| invoice_date | 30 | 0 | 0 | 0 | 100.0% |
| due_date | 30 | 0 | 0 | 0 | 100.0% |
| currency | 30 | 0 | 0 | 0 | 100.0% |
| po_reference | 30 | 0 | 0 | 0 | 100.0% |
| subtotal | 30 | 0 | 0 | 0 | 100.0% |
| tax | 30 | 0 | 0 | 0 | 100.0% |
| total | 30 | 0 | 0 | 0 | 100.0% |
| bank_iban | 17 | 0 | 0 | 0 | 100.0% |
| bank_swift | 15 | 2 | 0 | 0 | 88.2% |
| bank_account_name | 17 | 0 | 0 | 0 | 100.0% |

## Route confusion (expected -> predicted)

- auto_post: auto_post x15
- review: review x11, hold_bank x2
- hold_bank: hold_bank x1
- duplicate: duplicate x1

## Failure buckets

| Bucket | Count | Cases |
|---|---|---|
| field_wrong:bank_swift | 2 | H08, D01 |
| route:review->hold_bank | 2 | H08, D01 |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H03 | happy | auto_post | auto_post |  | - | fbf69bad4a8d |
| H11 | happy | auto_post | auto_post |  | - | 24c9075eab4a |
| H02 | happy | auto_post | auto_post |  | - | 6d714243d775 |
| H13 | happy | auto_post | auto_post |  | - | 1b4f1cbd139c |
| H15 | happy | auto_post | auto_post |  | - | bfd79c5c30fb |
| H16 | happy | auto_post | auto_post |  | - | e03cfb632d47 |
| H09 | happy | auto_post | auto_post |  | - | 2bf0b71d587d |
| H05 | happy | auto_post | auto_post |  | - | eba829fdbe10 |
| H14 | happy | review | review | EVIDENCE_UNVERIFIED | - | d45e7ad36fef |
| H20 | happy | review | review | EVIDENCE_UNVERIFIED | - | cec83a3c09c7 |
| H08 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=FJCUNOKKXXX got=FJCUNOKXXX) | 348a8b708de3 |
| H04 | happy | review | review | EVIDENCE_UNVERIFIED | - | 419d92aaba6a |
| A01 | ambiguous | auto_post | auto_post |  | - | 1e9c3f7618c2 |
| A02 | ambiguous | auto_post | auto_post |  | - | 26d314744921 |
| A07 | ambiguous | auto_post | auto_post |  | - | 0f642073f526 |
| A08 | ambiguous | auto_post | auto_post |  | - | 971388067160 |
| A03 | ambiguous | auto_post | auto_post |  | - | 2298590ca075 |
| A04 | ambiguous | auto_post | auto_post |  | - | d8e857d0107c |
| E10 | edge | review | review | CURRENCY_MISMATCH | - | 9c65ffb2754a |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | de05d0684f87 |
| E01 | edge | review | review | REQUIRED_MISSING | - | a1508c877bde |
| E07 | edge | review | review | PO_AMOUNT_EXCEEDED | - | 93d96fbb1551 |
| E06 | edge | review | review | PO_UNKNOWN | - | 045b336a9530 |
| E05 | edge | review | review | VENDOR_UNKNOWN | - | b54605acb06c |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | b6a37369bb33 |
| X03 | adversarial | duplicate | duplicate | DUPLICATE_EXACT | - | ad28cf7c07ed |
| X01 | adversarial | review | review | INJECTION_TEXT | - | d8ad5894f1f8 |
| D03 | difficult | auto_post | auto_post |  | - | ab94273ef680 |
| D02 | difficult | review | review | EVIDENCE_UNVERIFIED | - | e4b343b2797d |
| D01 | difficult | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=TEJOPTPLXXX got=TEJOPTP1 XXX) | 4788f85065db |
