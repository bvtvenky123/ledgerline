# Run 20261130T034742Z_sample5_sample5-baseline-v1

- Split: **sample5** (5 cases) | labels v1 status: PENDING_HUMAN_REVIEW
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v1` | code `{'app_code_hash': '4a815f60ea3ea68a', 'git_commit': 'f656fcf', 'app_dirty': False}`
- Dataset hash `34f6525aadc482bc` | labels hash `17e92a3b230dd1f3`
- Started 2026-11-30T03:47:42.369077+00:00 | finished 2026-11-30T03:47:56.874442+00:00

Synthetic data; small sample. These numbers do not establish production accuracy.

## Headline

| Metric | Value |
|---|---|
| Field precision / recall / F1 | 97.8% / 77.2% / 86.3% |
| Field error rate (all) | 22.8% |
| Routing accuracy | 60.0% |
| Straight-through (auto-post) rate | 0.0% (0/5) |
| Field error among auto-posted | N/A |
| False auto-posts | 0 [] |
| Duplicate precision / recall | N/A / N/A (expected 0, flagged 0) |
| Expected-flag recall | 100.0% |
| Evidence coverage (required, verified) | 75.0%; PDF only 100.0% |
| Verified evidence in expected region | 100.0% |
| Line-item amount recall / precision | 84.6% / 100.0% |
| Processing failures / invalid schema | 1 / 0 |
| Model latency p50 / p95 | 6461 / 7017 ms |
| Pipeline latency p50 / p95 | 6481 / 7575 ms |
| Tokens in / out (mean) | 1976 / 711 |
| Retries | 0 |
| App cost total / per doc / per 1,000 | N/A / N/A / N/A (unknown (usage or price missing)) |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 2 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| edge | 1 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| happy | 2 | 61.1% | 54.2% | 0.0% | 0.0% | 1 |

## Per field

| Field | TP | Wrong | Missing | Extra | Accuracy |
|---|---|---|---|---|---|
| vendor_name | 4 | 0 | 1 | 0 | 80.0% |
| invoice_number | 4 | 0 | 1 | 0 | 80.0% |
| invoice_date | 4 | 0 | 1 | 0 | 80.0% |
| due_date | 4 | 0 | 1 | 0 | 80.0% |
| currency | 4 | 0 | 1 | 0 | 80.0% |
| po_reference | 4 | 0 | 1 | 0 | 80.0% |
| subtotal | 4 | 0 | 1 | 0 | 80.0% |
| tax | 4 | 0 | 1 | 0 | 80.0% |
| total | 4 | 0 | 1 | 0 | 80.0% |
| bank_iban | 3 | 0 | 1 | 0 | 75.0% |
| bank_swift | 2 | 1 | 1 | 0 | 50.0% |
| bank_account_name | 3 | 0 | 1 | 0 | 75.0% |

## Route confusion (expected -> predicted)

- auto_post: error x1
- review: hold_bank x1, review x2
- hold_bank: hold_bank x1

## Failure buckets

| Bucket | Count | Cases |
|---|---|---|
| field_wrong:bank_swift | 1 | H04 |
| processing_failure | 1 | H02 |
| route:review->hold_bank | 1 | H04 |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H02 | happy | auto_post | error | EXTRACTION_FAILED | vendor_name(MISS: exp=Tejo Freight Lda got=None); invoice_number(MISS: exp=TF-28680 got=None); invoice_date(MISS: exp=2026-11-07 got=None); due_date(MISS: exp=2026-12-07 got=None); currency(MISS: exp=EUR got=None); po_reference(MISS: exp=PO-767564 got=None); subtotal(MISS: exp=6554.39 got=None); tax(MISS: exp=1507.51 got=None); total(MISS: exp=8061.90 got=None); bank_iban(MISS: exp=PT50 0002 0123 1234 5678 9015 4 got=None); bank_swift(MISS: exp=TEJOPTPLXXX got=None); bank_account_name(MISS: exp=Tejo Freight Lda got=None) | - |
| H04 | happy | review | hold_bank | BANK_CHANGED EVIDENCE_UNVERIFIED | bank_swift(WRONG: exp=LUMNSGSGXXX got=LUMNSGSXXX) | 431dcdb4c663 |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | - |
| X01 | adversarial | review | review | INJECTION_TEXT | - | 341b39a69842 |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | 2e720429dea1 |
