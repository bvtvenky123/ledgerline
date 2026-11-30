"""Evaluator-input checks for judge-v2 (offline; no model call). The human calibration page and the LLM judge
must receive the same reference data and policy, including purchase orders."""
import json
from pathlib import Path
from types import SimpleNamespace

from evals import judge as J

ROOT = Path(__file__).resolve().parent.parent
RUN = ROOT / "evals" / "runs" / "20261130T060412Z_dev_dev-rules-v2-clean"


def preds():
    return [json.loads(l) for l in (RUN / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]


def fixtures(cid):
    return json.loads((ROOT / "data" / "cases" / cid / "fixtures.json").read_text(encoding="utf-8"))


def test_h03_reference_includes_po_and_vendor_requirement():
    p = next(x for x in preds() if x["case_id"] == "H03")
    ctx = J.reference_context(p, fixtures("H03"))
    assert any(po["po_number"] == "PO-706941" for po in ctx["purchase_orders"])
    assert ctx["vendor_master"][0]["requires_po"] is True


def test_every_case_shows_its_po_or_has_po_unknown_finding():
    for p in preds():
        ctx = J.reference_context(p, fixtures(p["case_id"]))
        ref = (p.get("invoice") or {}).get("po_reference")
        shown = any(J._num(x["po_number"]) == J._num(ref) for x in ctx["purchase_orders"])
        assert shown or any(f["code"] == "PO_UNKNOWN" for f in p["findings"]), p["case_id"]


def test_judge_input_contains_reference_data_and_policy():
    p = next(x for x in preds() if x["case_id"] == "H03")
    doc = SimpleNamespace(text_layer="Invoice text", page_png=b"\x89PNG")
    content = J.build_content(p, doc, fixtures("H03"))
    text = "\n".join(c.get("text", "") for c in content)
    assert "REFERENCE_DATA" in text and "PO-706941" in text and "POLICY" in text
    assert "PO_MISSING" in text and "deterministic checks passed" in text


def test_unknown_vendor_shows_vendor_list():
    p = next(x for x in preds() if x["case_id"] == "E05")
    ctx = J.reference_context(p, fixtures("E05"))
    assert ctx["matched_vendor_id"] is None and len(ctx["vendor_master"]) > 1 and ctx["vendor_master_note"]
