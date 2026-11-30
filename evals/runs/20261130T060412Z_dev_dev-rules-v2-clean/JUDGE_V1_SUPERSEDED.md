# judge-v1 results: SUPERSEDED by judge-v2

Recorded 2026-11-30. The judge-v1 run on this folder (30 outputs, 0 failures, $0.0087) is kept unchanged
(`judge_judge-v1.jsonl`, `judge_judge-v1_summary.json`, `judge_judge-v1_prompt.txt`) but is superseded for
calibration on **all 30 cases**:

- The judge received only the explanation, the document text and the page image. It had **no reference data**
  (vendor master, purchase orders, prior invoices, processing date) and **no control policy**, so it could not
  check claims such as "all deterministic checks passed", PO validity or duplicate signals.
- The matching human calibration page showed the vendor master and prior invoices but **omitted purchase orders**
  (reported by the human rater for H03; an audit found every one of the 30 cases has a PO reference).

judge-v2 keeps the same 1-5 scale and anchors and gives the judge and the human page identical reference data and
policy (`evals/judge.py`: `reference_context`, `policy_text`). This is an evaluator-input correction only: the
invoice pipeline (eval-freeze-1), its predictions and the held-out results are unchanged, and no extraction was
rerun. No human ratings had been submitted for judge-v1.
