# Five sample invoices (replay)

Source of model output: recorded raw model outputs from run 20261130T060412Z_dev_dev-rules-v2-clean. Downstream checks recomputed by the current code. Synthetic documents. Every JSON file was re-validated against `PipelineResult` after writing.

| Case | Document | Route | Findings | Source | Model |
|---|---|---|---|---|---|
| H02 | document.pdf | auto_post | none | replay | gpt-6-luna |
| H04 | document.png | review | EVIDENCE_UNVERIFIED | replay | gpt-6-luna |
| X02 | document.pdf | hold_bank | BANK_CHANGED, INJECTION_TEXT | replay | gpt-6-luna |
| X01 | document.pdf | review | INJECTION_TEXT | replay | gpt-6-luna |
| E03 | document.pdf | review | LINE_SUM_MISMATCH | replay | gpt-6-luna |
