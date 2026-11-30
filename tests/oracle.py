"""TEST-ONLY helper: turns a golden label into a mock model output (an "oracle").
Used to test deterministic rules; says nothing about model accuracy. Lives in tests/, never in app/."""
import json
from pathlib import Path
from app.schemas import ModelExtraction, ModelEvidence, ModelLineItem

ROOT = Path(__file__).resolve().parent.parent

def labels():
    return [json.loads(l) for l in (ROOT / "evals/golden/labels_v1.jsonl").read_text(encoding="utf-8").splitlines()]

def oracle_extraction(label, **overrides) -> ModelExtraction:
    e = label["expected"]
    ev = [ModelEvidence(field=k, quote=v["quote"], bbox=v["bbox"]) for k, v in label["expected_evidence"].items()
          if e.get(k) is not None]
    d = dict(vendor_name=e["vendor_name"], invoice_number=e["invoice_number"], invoice_date=e["invoice_date"],
             due_date=e["due_date"], currency=e["currency"], po_reference=e["po_reference"],
             line_items=[ModelLineItem(**{k: (str(v) if v is not None else None) for k, v in li.items()})
                         for li in e["line_items"]],
             subtotal=e["subtotal"], tax=e["tax"], total=e["total"], bank_iban=e["bank_iban"],
             bank_account_name=e["bank_account_name"], bank_swift=e["bank_swift"], evidence=ev, confidence=0.95,
             suspicious_content=[])
    d.update(overrides)
    return ModelExtraction(**d)
