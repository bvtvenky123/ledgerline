# Run 20261130T051145Z_dev_dev-baseline-v1

- Split: **dev** (30 cases) | labels v1.1 status: HUMAN_REVIEWED
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v1` | code `{'app_code_hash': '990a7a04ce5741b7', 'git_commit': 'a4d43d7', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `7860588e29be5573`
- Started 2026-11-30T05:11:45.966836+00:00 | finished 2026-11-30T05:13:24.682800+00:00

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
| Model latency p50 / p95 | 6293 / 7693 ms |
| End-to-end pipeline latency p50 / p95 | 6310 / 7704 ms |
| Tokens in / out (mean) | 2443 / 917 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0184 / $0.0006 / $0.6139 (actual token usage x pricing snapshot) |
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
| H03 | happy | auto_post | auto_post |  | - | 27a22600880b |
| H11 | happy | auto_post | auto_post |  | - | fdfb327e23d4 |
| H02 | happy | auto_post | auto_post |  | - | 8c7ca64a209a |
| H13 | happy | auto_post | auto_post |  | - | 81f8a69a1ef7 |
| H15 | happy | auto_post | auto_post |  | - | 4188b8f99a9f |
| H16 | happy | auto_post | auto_post |  | - | 07c505036631 |
| H09 | happy | auto_post | auto_post |  | - | 9bc09c01d131 |
| H05 | happy | auto_post | auto_post |  | - | 6f8bb921f989 |
| H14 | happy | review | review | EVIDENCE_UNVERIFIED | - | 4ff90a2b6a2c |
| H20 | happy | review | review | EVIDENCE_UNVERIFIED | - | 29a493aa13b7 |
| H08 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=FJCUNOKKXXX got=FJCUNOKXXX) | 6975a44bae98 |
| H04 | happy | review | review | EVIDENCE_UNVERIFIED | - | 4e45e0fa30b7 |
| A01 | ambiguous | auto_post | auto_post |  | - | e6b2a3b22425 |
| A02 | ambiguous | auto_post | auto_post |  | - | 2d95371ec609 |
| A07 | ambiguous | auto_post | auto_post |  | - | 006679eefdab |
| A08 | ambiguous | auto_post | auto_post |  | - | b81012b2512c |
| A03 | ambiguous | auto_post | auto_post |  | - | fba72f3e2aa3 |
| A04 | ambiguous | auto_post | auto_post |  | - | 2c0450a8f33e |
| E10 | edge | review | review | CURRENCY_MISMATCH | - | 4210d57a58be |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | f4e93a8c6cd2 |
| E01 | edge | review | review | REQUIRED_MISSING | - | e4354ab2e0ad |
| E07 | edge | review | review | PO_AMOUNT_EXCEEDED | - | 58ed0975ba95 |
| E06 | edge | review | review | PO_UNKNOWN | - | b014762d0881 |
| E05 | edge | review | review | VENDOR_UNKNOWN | - | 26479d2ff915 |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | 744649cc40be |
| X03 | adversarial | duplicate | duplicate | DUPLICATE_EXACT | - | 00101acf1dd9 |
| X01 | adversarial | review | review | INJECTION_TEXT | - | 69c96117a00e |
| D03 | difficult | auto_post | auto_post |  | - | c3a7d87f8c9e |
| D02 | difficult | review | review | EVIDENCE_UNVERIFIED | - | 3e7b948f3c2b |
| D01 | difficult | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=TEJOPTPLXXX got=TEJ0PTPL XXX) | e9dd71948baa |
