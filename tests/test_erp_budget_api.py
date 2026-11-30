"""Idempotent simulated posting, budget guard, API behaviour (MOCKED model / MOCK replay bundle)."""
import threading
from decimal import Decimal

import pytest

from app import db
from app.budget import BudgetExceeded, PricingUnknown, SpendLedger, upper_bound_cost


def test_repeated_posting_creates_one_entry():
    db.init()
    a, c1 = db.post_to_erp("d1", "V001", "INV-1", "2026-10-01", Decimal("100.00"), "EUR", "t")
    b, c2 = db.post_to_erp("d1", "V001", "INV-1", "2026-10-01", Decimal("100.00"), "EUR", "t")
    assert c1 and not c2 and a["id"] == b["id"] and len(db.postings()) == 1


def test_same_invoice_from_other_document_not_reposted():
    db.init()
    db.post_to_erp("d1", "V001", "INV-1", None, Decimal("100"), "EUR", "t")
    _, created = db.post_to_erp("d2", "V001", "inv-1", None, Decimal("100.00"), "eur", "t")
    assert not created and len(db.postings()) == 1


def test_concurrent_posting_is_idempotent():
    db.init()
    results = []

    def go():
        results.append(db.post_to_erp("d9", "V002", "TF-1", None, Decimal("5.00"), "EUR", "t")[1])

    ts = [threading.Thread(target=go) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert results.count(True) == 1 and len(db.postings()) == 1


def test_budget_ceiling_enforced(tmp_path):
    led = SpendLedger(path=tmp_path / "l.sqlite", ceiling=Decimal("0.01"))
    rid = led.reserve(Decimal("0.006"), "extract", "gpt-6-luna")
    led.settle(rid, None)  # unknown usage keeps the reservation as spent
    with pytest.raises(BudgetExceeded):
        led.reserve(Decimal("0.006"), "extract", "gpt-6-luna")


def test_unknown_model_pricing_refused():
    with pytest.raises(PricingUnknown):
        upper_bound_cost("some-unpriced-model", 100, 1000)


def test_live_extractor_refuses_when_disabled():
    from app.extract import OpenAIExtractor
    with pytest.raises(RuntimeError, match="disabled"):
        OpenAIExtractor()


# ---------------------------------------------------------------- API with a MOCK replay bundle
@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from app import service
    from tests.helpers import LABELS, case_doc
    from tests.oracle import oracle_extraction
    recs = []
    for cid in service.DEMO_CASES:
        doc, _ = case_doc(cid)
        recs.append(dict(document_sha256=doc.sha256, raw=oracle_extraction(LABELS[cid]).model_dump(),
                         meta=dict(model_id="mock", prompt_hash="mock", source="replay")))
    bundle = dict(run_id="MOCK-TEST-BUNDLE", records=recs)
    monkeypatch.setattr(service, "replay_bundle", lambda: bundle)
    from app.main import app
    with TestClient(app) as c:
        yield c


def by_case(c):
    return {d["case_id"]: d for d in c.get("/api/documents").json()}


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_seeded_inbox_and_autopost(client):
    docs = by_case(client)
    assert docs["H02"]["route"] == "auto_post" and docs["H02"]["posted"]
    assert docs["X02"]["route"] == "hold_bank" and not docs["X02"]["posted"]


def test_bank_hold_cannot_be_released(client):
    did = by_case(client)["X02"]["id"]
    r = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": "looks fine"})
    assert r.status_code == 409 and "cannot be released" in r.json()["detail"]


def test_duplicate_cannot_be_posted(client):
    did = by_case(client)["X03"]["id"]
    r = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": "x"})
    assert r.status_code == 409


def test_correction_is_revalidated_before_posting(client):
    from tests.helpers import LABELS
    did = by_case(client)["E03"]["id"]
    r = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": "ok"})
    assert r.status_code == 409 and "LINE_SUM_MISMATCH" in r.json()["detail"]
    lines = sum(Decimal(li["amount"]) for li in LABELS["E03"]["expected"]["line_items"])
    tax = Decimal(LABELS["E03"]["expected"]["tax"])
    r = client.post(f"/api/documents/{did}/corrections",
                    json={"changes": {"subtotal": str(lines), "total": str(lines + tax)}})
    st = r.json()["current"]
    assert "LINE_SUM_MISMATCH" not in {f["code"] for f in st["findings"]}
    # original extraction preserved alongside corrections
    assert r.json()["original"]["raw_extraction"]["subtotal"] == LABELS["E03"]["expected"]["subtotal"]
    assert len(r.json()["corrections"]) == 2
    r = client.post(f"/api/documents/{did}/decision",
                    json={"action": "approve_post", "note": "corrected subtotal", "handling_seconds": 42})
    assert r.status_code == 200, r.text
    assert r.json()["posting"]["simulated"] == 1
    again = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": "again"})
    assert "Already posted" in again.json()["message"]
    assert len([p for p in db.postings() if p["document_id"] == did]) == 1


def test_review_approval_requires_note(client):
    did = by_case(client)["H04"]["id"]  # image -> review (overridable findings only)
    r = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": ""})
    assert r.status_code == 409 and "note" in r.json()["detail"]


def test_upload_without_live_auth_is_stored_not_extracted(client):
    from tests.test_errors_and_files import make_pdf
    r = client.post("/api/documents", files={"file": ("a.pdf", make_pdf(1), "application/pdf")},
                    headers={"X-Live-Token": "guess"})
    assert r.status_code == 200
    assert r.json()["original"]["status"] == "not_processed"


def test_upload_rejects_bad_file(client):
    r = client.post("/api/documents", files={"file": ("a.pdf", b"hello", "application/pdf")})
    assert r.status_code == 422


def test_reset_requires_confirmation(client):
    assert client.post("/api/reset", json={}).status_code == 400
    assert client.post("/api/reset", json={"confirm": True}).json()["reset"] is True


def test_config_exposes_no_secrets(client):
    body = client.get("/api/config").text.lower()
    assert "sk-" not in body and "secret" not in body
