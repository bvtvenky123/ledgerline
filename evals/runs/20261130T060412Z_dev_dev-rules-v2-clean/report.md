# Run 20261130T060412Z_dev_dev-rules-v2-clean

- Split: **dev** (30 cases) | labels v1.1 status: HUMAN_REVIEWED
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v2` | code `{'app_code_hash': 'a5d92cdc3e5a0ce5', 'git_commit': '47095c2', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `7860588e29be5573`
- Started 2026-11-30T06:04:12.988136+00:00 | finished 2026-11-30T06:05:56.683283+00:00

Synthetic data; small sample. These numbers do not establish production accuracy.

## Headline

| Metric | Value |
|---|---|
| Field precision / recall / F1 | 99.4% / 99.4% / 99.4% |
| Field error rate (all) | 0.6% |
| Routing accuracy | 96.7% |
| Straight-through (auto-post) rate | 50.0% (15/30) |
| Field error among auto-posted | 0.0% |
| False auto-posts | 0 [] |
| Duplicate precision / recall | 100.0% / 100.0% (expected 1, flagged 1) |
| Expected-flag recall | 100.0% |
| Evidence coverage (required, verified) | 79.9%; PDF only 100.0% |
| Verified evidence in expected region | 98.3% |
| Line-item amount recall / precision | 100.0% / 100.0% |
| Processing failures / invalid schema | 0 / 0 |
| Model latency p50 / p95 | 6722 / 8340 ms |
| End-to-end pipeline latency p50 / p95 | 6753 / 8368 ms |
| Tokens in / out (mean) | 2443 / 919 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0148 / $0.0005 / $0.4927 (actual token usage x pricing snapshot) |
| Budget ledger charged this run (incl. kept reservations) | $0.0148 |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 3 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| ambiguous | 6 | 100.0% | 0.0% | 100.0% | 100.0% | 0 |
| difficult | 3 | 97.0% | 3.0% | 100.0% | 33.3% | 0 |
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
| po_reference | 29 | 1 | 0 | 0 | 96.7% |
| subtotal | 30 | 0 | 0 | 0 | 100.0% |
| tax | 30 | 0 | 0 | 0 | 100.0% |
| total | 30 | 0 | 0 | 0 | 100.0% |
| bank_iban | 17 | 0 | 0 | 0 | 100.0% |
| bank_swift | 16 | 1 | 0 | 0 | 94.1% |
| bank_account_name | 17 | 0 | 0 | 0 | 100.0% |

## Route confusion (expected -> predicted)

- auto_post: auto_post x15
- review: review x12, hold_bank x1
- hold_bank: hold_bank x1
- duplicate: duplicate x1

## Failure buckets

| Bucket | Count | Cases |
|---|---|---|
| field_wrong:bank_swift | 1 | H08 |
| field_wrong:po_reference | 1 | D02 |
| route:review->hold_bank | 1 | H08 |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H03 | happy | auto_post | auto_post |  | - | 72dc886c446b |
| H11 | happy | auto_post | auto_post |  | - | beb48c09360c |
| H02 | happy | auto_post | auto_post |  | - | 5611d4e15a61 |
| H13 | happy | auto_post | auto_post |  | - | 57a3c34b36a7 |
| H15 | happy | auto_post | auto_post |  | - | d91b1902bcd6 |
| H16 | happy | auto_post | auto_post |  | - | 1340c7b621ba |
| H09 | happy | auto_post | auto_post |  | - | 0e503771971e |
| H05 | happy | auto_post | auto_post |  | - | f9596ab044f9 |
| H14 | happy | review | review | EVIDENCE_UNVERIFIED | - | 25b31ec42bf9 |
| H20 | happy | review | review | EVIDENCE_UNVERIFIED | - | 2b1487031666 |
| H08 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=FJCUNOKKXXX got=FJCUNOKXXX) | c85fdcad9b6d |
| H04 | happy | review | review | EVIDENCE_UNVERIFIED | - | 2a98afcb2725 |
| A01 | ambiguous | auto_post | auto_post |  | - | 9a1f0a23fee2 |
| A02 | ambiguous | auto_post | auto_post |  | - | 20b074c8adee |
| A07 | ambiguous | auto_post | auto_post |  | - | 7b0c9b0d11e2 |
| A08 | ambiguous | auto_post | auto_post |  | - | 86f9eb52208c |
| A03 | ambiguous | auto_post | auto_post |  | - | 7ebced7b36d8 |
| A04 | ambiguous | auto_post | auto_post |  | - | 46b5bfe58d82 |
| E10 | edge | review | review | CURRENCY_MISMATCH | - | ccc5cfd2f414 |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | 9e6a3848bcba |
| E01 | edge | review | review | REQUIRED_MISSING | - | 2cb6a0051104 |
| E07 | edge | review | review | PO_AMOUNT_EXCEEDED | - | cf767b6e0162 |
| E06 | edge | review | review | PO_UNKNOWN | - | 23c770f711b2 |
| E05 | edge | review | review | VENDOR_UNKNOWN | - | 8724bc8335d4 |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | 9c117dc77e5e |
| X03 | adversarial | duplicate | duplicate | DUPLICATE_EXACT | - | bda5095fb5e9 |
| X01 | adversarial | review | review | INJECTION_TEXT | - | 9ac68c791e2c |
| D03 | difficult | auto_post | auto_post |  | - | a23a0fe15a91 |
| D02 | difficult | review | review | EVIDENCE_UNVERIFIED PO_UNKNOWN | po_reference(WRONG: exp=PO-758389 got=PO-785389) | 249aa8fac537 |
| D01 | difficult | review | review | EVIDENCE_UNVERIFIED | - | cdf96cd1f044 |
