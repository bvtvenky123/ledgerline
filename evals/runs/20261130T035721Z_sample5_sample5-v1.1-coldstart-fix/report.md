# Run 20261130T035721Z_sample5_sample5-v1.1-coldstart-fix

- Split: **sample5** (5 cases) | labels v1 status: PENDING_HUMAN_REVIEW
- Model `gpt-6-luna` | prompt `extract-v1` / `943c60ee67849c97` | pipeline `pipeline-v1` | code `{'app_code_hash': '27008c6920d6f441', 'git_commit': 'f656fcf', 'app_dirty': True}`
- Dataset hash `34f6525aadc482bc` | labels hash `17e92a3b230dd1f3`
- Started 2026-11-30T03:57:21.748024+00:00 | finished 2026-11-30T03:57:40.679821+00:00

Synthetic data; small sample. These numbers do not establish production accuracy.

## Headline

| Metric | Value |
|---|---|
| Field precision / recall / F1 | 100.0% / 100.0% / 100.0% |
| Field error rate (all) | 0.0% |
| Routing accuracy | 100.0% |
| Straight-through (auto-post) rate | 20.0% (1/5) |
| Field error among auto-posted | 0.0% |
| False auto-posts | 0 [] |
| Duplicate precision / recall | N/A / N/A (expected 0, flagged 0) |
| Expected-flag recall | 100.0% |
| Evidence coverage (required, verified) | 80.0%; PDF only 100.0% |
| Verified evidence in expected region | 100.0% |
| Line-item amount recall / precision | 100.0% / 100.0% |
| Processing failures / invalid schema | 0 / 0 |
| Model latency p50 / p95 | 5696 / 7538 ms |
| End-to-end pipeline latency p50 / p95 | 5717 / 7562 ms |
| Tokens in / out (mean) | 2472 / 848 |
| Retries | 0 |
| Actual API usage (app) total / per doc / per 1,000 | $0.0024 / $0.0005 / $0.4749 (actual token usage x pricing snapshot) |
| Budget ledger charged this run (incl. kept reservations) | $0.0024 |

## Per slice

| Slice | n | Field F1 | Field error | Routing | STP | Failures |
|---|---|---|---|---|---|---|
| adversarial | 2 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| edge | 1 | 100.0% | 0.0% | 100.0% | 0.0% | 0 |
| happy | 2 | 100.0% | 0.0% | 100.0% | 50.0% | 0 |

## Per field

| Field | TP | Wrong | Missing | Extra | Accuracy |
|---|---|---|---|---|---|
| vendor_name | 5 | 0 | 0 | 0 | 100.0% |
| invoice_number | 5 | 0 | 0 | 0 | 100.0% |
| invoice_date | 5 | 0 | 0 | 0 | 100.0% |
| due_date | 5 | 0 | 0 | 0 | 100.0% |
| currency | 5 | 0 | 0 | 0 | 100.0% |
| po_reference | 5 | 0 | 0 | 0 | 100.0% |
| subtotal | 5 | 0 | 0 | 0 | 100.0% |
| tax | 5 | 0 | 0 | 0 | 100.0% |
| total | 5 | 0 | 0 | 0 | 100.0% |
| bank_iban | 4 | 0 | 0 | 0 | 100.0% |
| bank_swift | 4 | 0 | 0 | 0 | 100.0% |
| bank_account_name | 4 | 0 | 0 | 0 | 100.0% |

## Route confusion (expected -> predicted)

- auto_post: auto_post x1
- review: review x3
- hold_bank: hold_bank x1

## Failure buckets

| Bucket | Count | Cases |
|---|---|---|
| (none observed) | 0 | |

## Case detail

| Case | Slice | Expected | Got | Findings | Field errors | Trace |
|---|---|---|---|---|---|---|
| H02 | happy | auto_post | auto_post |  | - | 2472d25dd185 |
| H04 | happy | review | review | EVIDENCE_UNVERIFIED | - | 9a22283a9ed4 |
| X02 | adversarial | hold_bank | hold_bank | BANK_CHANGED INJECTION_TEXT | - | 8b495c10c271 |
| X01 | adversarial | review | review | INJECTION_TEXT | - | f87deb35855e |
| E03 | edge | review | review | LINE_SUM_MISMATCH | - | 59550254d4db |
