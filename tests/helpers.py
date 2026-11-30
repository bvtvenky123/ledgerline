import json
from pathlib import Path

from app.extract import MockExtractor
from app.files import load_document
from app.pipeline import process
from tests.oracle import labels, oracle_extraction

ROOT = Path(__file__).resolve().parent.parent
LABELS = {l["case_id"]: l for l in labels()}


def case_doc(cid):
    d = ROOT / "data" / "cases" / cid
    f = next(p for p in d.iterdir() if p.name.startswith("document"))
    return load_document(f.read_bytes(), f.name), json.loads((d / "fixtures.json").read_text())


def run_case(cid, extra_prior=None, **overrides):
    doc, fx = case_doc(cid)
    ext = oracle_extraction(LABELS[cid], **overrides)
    return process(doc, fx, MockExtractor(lambda _d: ext), extra_prior=extra_prior)


def codes(res):
    return {f.code for f in res.findings}
