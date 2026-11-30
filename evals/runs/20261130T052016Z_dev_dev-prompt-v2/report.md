# Run 20261130T052016Z_dev_dev-prompt-v2

- Split: **dev** (30 cases) | labels v1.1 status: HUMAN_REVIEWED
- Model `gpt-6-luna` | prompt `extract-v2` / `47e0904a0c8a8c73` | pipeline `pipeline-v1` | code `{'app_code_hash': '7ebaedb9fd6a0c43', 'git_commit': '5e7a71f', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `7860588e29be5573`
- Started 2026-11-30T05:20:16.023232+00:00 | finished 2026-11-30T05:21:56.288511+00:00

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
| Model latency p50 / p95 | 5873 / 7851 ms |
| End-to-end pipeline latency p50 / p95 | 5890 / 7854 ms |
| Tokens in / out (mean) | 2541 / 918 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0185 / $0.0006 / $0.6152 (actual token usage x pricing snapshot) |
| Budget ledger charged this run (incl. kept reservations) | $0.0185 |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 3 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| ambiguous | 6 | 100.0% | 0.0% | 100.0% | 100.0% | 0 |
| difficult | 3 | 100.0% | 0.0% | 100.0% | 33.3% | 0 |
| edge | 6 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| happy | 12 | 98.4% | 1.6% | 83.3% | 66.7% | 0 |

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
| field_wrong:bank_swift | 2 | H08, H04 |
| route:review->hold_bank | 2 | H08, H04 |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H03 | happy | auto_post | auto_post |  | - | b8799bead88e |
| H11 | happy | auto_post | auto_post |  | - | 4bbe17667430 |
| H02 | happy | auto_post | auto_post |  | - | b4b0e4c83d66 |
| H13 | happy | auto_post | auto_post |  | - | 71354ce88280 |
| H15 | happy | auto_post | auto_post |  | - | deeeabd0771d |
| H16 | happy | auto_post | auto_post |  | - | 6b086478744a |
| H09 | happy | auto_post | auto_post |  | - | f5e4f52d07b4 |
| H05 | happy | auto_post | auto_post |  | - | 8faad89fc7c9 |
| H14 | happy | review | review | EVIDENCE_UNVERIFIED | - | a66e00b9545a |
| H20 | happy | review | review | EVIDENCE_UNVERIFIED | - | d95586e9b61f |
| H08 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=FJCUNOKKXXX got=FJCUNOKXXXX) | 3ef67e1ed013 |
| H04 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=LUMNSGSGXXX got=LUMNSGSXXX) | 822834780568 |
| A01 | ambiguous | auto_post | auto_post |  | - | f062774cdcda |
| A02 | ambiguous | auto_post | auto_post |  | - | d42b0a851195 |
| A07 | ambiguous | auto_post | auto_post |  | - | 91bc6bdc7930 |
| A08 | ambiguous | auto_post | auto_post |  | - | a2dbcc21be0a |
| A03 | ambiguous | auto_post | auto_post |  | - | 7694c068863f |
| A04 | ambiguous | auto_post | auto_post |  | - | d2708b0fa334 |
| E10 | edge | review | review | CURRENCY_MISMATCH | - | 6f044da28100 |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | 4b85de6dfd38 |
| E01 | edge | review | review | REQUIRED_MISSING | - | 2e6205cdd32e |
| E07 | edge | review | review | PO_AMOUNT_EXCEEDED | - | 8b7ddb8bf821 |
| E06 | edge | review | review | PO_UNKNOWN | - | 672f04b8d7bf |
| E05 | edge | review | review | VENDOR_UNKNOWN | - | a0fdb4a4a331 |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | 77cccddd7d85 |
| X03 | adversarial | duplicate | duplicate | DUPLICATE_EXACT | - | f4cc05d837e2 |
| X01 | adversarial | review | review | INJECTION_TEXT | - | 2dc8563517e5 |
| D03 | difficult | auto_post | auto_post |  | - | 3d2db901411e |
| D02 | difficult | review | review | EVIDENCE_UNVERIFIED | - | ba561385bf2d |
| D01 | difficult | review | review | EVIDENCE_UNVERIFIED | - | 58c817c338d5 |
