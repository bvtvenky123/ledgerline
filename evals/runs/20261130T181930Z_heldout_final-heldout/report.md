# Run 20261130T181930Z_heldout_final-heldout

- Split: **heldout** (20 cases) | labels v1.2 status: HUMAN_REVIEWED
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v2` | code `{'app_code_hash': 'a5d92cdc3e5a0ce5', 'git_commit': 'fb99760', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `5271e42a3cf62b74`
- Started 2026-11-30T18:19:30.208669+00:00 | finished 2026-11-30T18:20:47.854612+00:00

Synthetic data; small sample. These numbers do not establish production accuracy.

## Headline

| Metric | Value |
|---|---|
| Field precision / recall / F1 | 99.5% / 99.5% / 99.5% |
| Field error rate (all) | 0.5% |
| Routing accuracy | 95.0% |
| Straight-through (auto-post) rate | 60.0% (12/20) |
| Field error among auto-posted | 0.0% |
| False auto-posts | 0 [] |
| Duplicate precision / recall | 100.0% / 100.0% (expected 2, flagged 2) |
| Expected-flag recall | 100.0% |
| Evidence coverage (required, verified) | 85.0%; PDF only 100.0% |
| Verified evidence in expected region | 95.3% |
| Line-item amount recall / precision | 100.0% / 100.0% |
| Processing failures / invalid schema | 0 / 0 |
| Model latency p50 / p95 | 7077 / 9426 ms |
| End-to-end pipeline latency p50 / p95 | 7104 / 9478 ms |
| Tokens in / out (mean) | 2460 / 938 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0125 / $0.0006 / $0.6273 (actual token usage x pricing snapshot) |
| Budget ledger charged this run (incl. kept reservations) | $0.0125 |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 2 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| ambiguous | 4 | 100.0% | 0.0% | 100.0% | 100.0% | 0 |
| difficult | 2 | 95.7% | 4.3% | 50.0% | 50.0% | 0 |
| edge | 4 | 100.0% | 0.0% | 100.0% | 25.0% | 0 |
| happy | 8 | 100.0% | 0.0% | 100.0% | 75.0% | 0 |

## Per field

| Field | TP | Wrong | Missing | Extra | Accuracy |
|---|---|---|---|---|---|
| vendor_name | 20 | 0 | 0 | 0 | 100.0% |
| invoice_number | 20 | 0 | 0 | 0 | 100.0% |
| invoice_date | 20 | 0 | 0 | 0 | 100.0% |
| due_date | 20 | 0 | 0 | 0 | 100.0% |
| currency | 20 | 0 | 0 | 0 | 100.0% |
| po_reference | 17 | 0 | 0 | 0 | 100.0% |
| subtotal | 20 | 0 | 0 | 0 | 100.0% |
| tax | 20 | 0 | 0 | 0 | 100.0% |
| total | 20 | 0 | 0 | 0 | 100.0% |
| bank_iban | 13 | 0 | 0 | 0 | 100.0% |
| bank_swift | 12 | 1 | 0 | 0 | 92.3% |
| bank_account_name | 13 | 0 | 0 | 0 | 100.0% |

## Route confusion (expected -> predicted)

- auto_post: auto_post x12
- review: review x6
- hold_bank: hold_bank x1
- duplicate: hold_bank x1

## Failure buckets

| Bucket | Count | Cases |
|---|---|---|
| field_wrong:bank_swift | 1 | D04 |
| route:duplicate->hold_bank | 1 | D04 |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H06 | happy | auto_post | auto_post |  | - | 8e49247d2e05 |
| H17 | happy | auto_post | auto_post |  | - | 847d631cd9bb |
| H07 | happy | auto_post | auto_post |  | - | b9b882f9a8ad |
| H01 | happy | auto_post | auto_post |  | - | 4bb7ad8700fd |
| H12 | happy | auto_post | auto_post |  | - | 688050dde15e |
| H19 | happy | auto_post | auto_post |  | - | 8aa9411febb9 |
| H18 | happy | review | review | EVIDENCE_UNVERIFIED | - | 9e59e749a794 |
| H10 | happy | review | review | EVIDENCE_UNVERIFIED | - | 726623f064e9 |
| A09 | ambiguous | auto_post | auto_post |  | - | 593fc1677541 |
| A05 | ambiguous | auto_post | auto_post |  | - | 6631b7b0242a |
| A06 | ambiguous | auto_post | auto_post |  | - | 4b3704d443e2 |
| A10 | ambiguous | auto_post | auto_post |  | - | 2b8519910918 |
| E08 | edge | review | review | DATE_INCONSISTENT | - | 77a775a149e2 |
| E09 | edge | auto_post | auto_post |  | - | 6d19cdae25c7 |
| E02 | edge | review | review | PO_MISSING | - | 3004c3351d9c |
| E04 | edge | review | review | TOTAL_MISMATCH | - | d6b9459e0fcc |
| X05 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | 8decc9b2c1f3 |
| X04 | adversarial | review | review | DUPLICATE_SUSPECTED | - | 9c2284c82534 |
| D04 | difficult | duplicate | hold_bank | BANK_CHANGED DUPLICATE_EXACT EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=FJCUNOKKXXX got=FJCUNOKXXXX) | f1c3984fcc89 |
| D05 | difficult | auto_post | auto_post |  | - | 4a7b2d742824 |
