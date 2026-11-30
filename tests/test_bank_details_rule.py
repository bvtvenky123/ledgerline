"""rules-v2 bank-details controls - MOCKED CONTROL TESTS.

Model output here is MOCKED (golden values with chosen fields blanked or replaced). These tests check the
deterministic controls only; they say nothing about how often the real model omits or misreads identifiers.
"""
import pytest

from app.bankdetect import detect, iban_checksum_ok
from app.pipeline import revalidate
from tests.helpers import LABELS, case_doc, codes, run_case
from tests.oracle import oracle_extraction


def reval(*a):
    _inv, _ev, findings, route, _r, _v, _d = revalidate(*a)
    return route.value, {f.code for f in findings}


# ------------------------------------------------------------------ detector (pure text, no model)
def test_detects_generator_label_style():
    pb = detect("Account name: Tejo Freight Lda\nIBAN: PT50 0002 0123 1234 5678 9015 4\nSWIFT/BIC: TEJOPTPLXXX")
    assert pb.iban_printed and pb.swift_printed
    assert pb.iban_values == ["PT50000201231234567890154"] and pb.swift_values == ["TEJOPTPLXXX"]


@pytest.mark.parametrize("text,swift", [
    ("BIC: DEUTDEFF", "DEUTDEFF"),
    ("SWIFT code: NLLG DE FF XXX", "NLLGDEFFXXX"),
    ("bic/swift - MRGDGB2LXXX", "MRGDGB2LXXX"),
])
def test_detects_other_swift_phrasings(text, swift):
    pb = detect(text)
    assert pb.swift_printed and pb.swift_values == [swift]


def test_labelled_iban_does_not_absorb_following_words():
    pb = detect("IBAN: US00 GLPC 0210 0002 1123 4567 BIC GLPCUS33XXX")
    assert pb.iban_values == ["US00GLPC0210000211234567"] and pb.swift_values == ["GLPCUS33XXX"]


def test_label_without_parseable_value_still_counts_as_printed():
    pb = detect("IBAN:\nSWIFT/BIC: (see attached letter)")
    assert pb.iban_printed and pb.swift_printed and not pb.iban_values and not pb.swift_values


def test_unlabelled_iban_needs_valid_checksum():
    assert iban_checksum_ok("DE44 5001 0517 5407 3249 31")
    assert detect("Pay to DE44 5001 0517 5407 3249 31 please").iban_printed
    assert not detect("Reference GB00 1234 5678 9012 3456 78").iban_printed  # checksum fails, no label


def test_no_false_positive_on_ordinary_invoice_text():
    pb = detect("Accounts Payable\nLUMEN PORT SERVICES PTE LTD\nInvoice LPS26-678\nTotal SGD 33,159.22\nBank fees: none")
    assert not pb.iban_printed and not pb.swift_printed


# ------------------------------------------------------------------ routing with MOCKED extraction
def test_x02_identifiers_omitted_blocks_instead_of_auto_post():
    r = run_case("X02", bank_iban=None, bank_swift=None)
    assert r.route.value == "review" and "BANK_DETAILS_MISSING" in codes(r)
    f = next(f for f in r.findings if f.code == "BANK_DETAILS_MISSING")
    assert f.severity.value == "block" and f.overridable is False


@pytest.mark.parametrize("omit", ["bank_iban", "bank_swift"])
def test_x02_partial_omission_keeps_bank_change_hold(omit):
    r = run_case("X02", **{omit: None})
    assert r.route.value == "hold_bank"
    assert {"BANK_CHANGED", "BANK_DETAILS_MISSING"} <= codes(r)


@pytest.mark.parametrize("omit", [dict(bank_swift=None), dict(bank_iban=None), dict(bank_iban=None, bank_swift=None)])
def test_legit_pdf_partial_or_full_omission_blocks_auto_post(omit):
    assert run_case("H02").route.value == "auto_post"  # control: complete extraction still auto-posts
    r = run_case("H02", **omit)
    assert r.route.value == "review" and "BANK_DETAILS_MISSING" in codes(r)


def test_values_copied_from_vendor_master_do_not_pass():
    master = next(v for v in case_doc("X02")[1]["vendors"] if v["vendor_id"] == LABELS["X02"]["expected"]["vendor_id"])
    r = run_case("X02", bank_iban=master["iban"], bank_swift=master["swift"])
    assert r.route.value != "auto_post" and "BANK_TEXT_MISMATCH" in codes(r) and "BANK_CHANGED" not in codes(r)


def test_legit_pdf_without_bank_details_keeps_existing_policy():
    assert LABELS["H03"]["format"] == "pdf" and LABELS["H03"]["expected"]["bank_iban"] is None
    r = run_case("H03")
    assert r.route.value == "auto_post" and not codes(r) & {"BANK_DETAILS_MISSING", "BANK_TEXT_MISMATCH"}


def test_image_documents_unchanged_rule_does_not_apply():
    r = run_case("H08", bank_iban=None, bank_swift=None)
    assert r.route.value == "review" and "BANK_DETAILS_MISSING" not in codes(r)  # no text layer (documented limit)


# ------------------------------------------------------------------ explicit verification via correction
def test_entering_printed_identifier_clears_block_and_reapplies_master_check():
    doc, fx = case_doc("H02")
    raw = oracle_extraction(LABELS["H02"], bank_swift=None).model_dump()
    assert reval(doc, raw, {}, fx)[0] == "review"
    route, cs = reval(doc, raw, {"bank_swift": LABELS["H02"]["expected"]["bank_swift"]}, fx)
    assert route == "auto_post" and not cs & {"BANK_DETAILS_MISSING", "BANK_TEXT_MISMATCH"}

    doc2, fx2 = case_doc("X02")
    raw2 = oracle_extraction(LABELS["X02"], bank_iban=None, bank_swift=None).model_dump()
    printed = {"bank_iban": LABELS["X02"]["expected"]["bank_iban"], "bank_swift": LABELS["X02"]["expected"]["bank_swift"]}
    assert reval(doc2, raw2, printed, fx2)[0] == "hold_bank"  # changed bank -> existing hold


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from app import service
    overrides = {"H02": dict(bank_swift=None), "X02": dict(bank_iban=None, bank_swift=None)}
    recs = []
    for cid in service.DEMO_CASES:
        doc, _ = case_doc(cid)
        recs.append(dict(document_sha256=doc.sha256,
                         raw=oracle_extraction(LABELS[cid], **overrides.get(cid, {})).model_dump(),
                         meta=dict(model_id="mock", prompt_hash="mock", source="replay")))
    monkeypatch.setattr(service, "replay_bundle", lambda: dict(run_id="MOCK-BANK-OMISSION", records=recs))
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_generic_review_note_is_not_bank_verification(client):
    docs = {d["case_id"]: d for d in client.get("/api/documents").json()}
    for cid in ("H02", "X02"):
        assert docs[cid]["route"] == "review" and not docs[cid]["posted"]
        r = client.post(f"/api/documents/{docs[cid]['id']}/decision",
                        json={"action": "approve_post", "note": "Checked, looks fine"})
        assert r.status_code == 409 and "BANK_DETAILS_MISSING" in r.json()["detail"]
    # X02: entering the printed identifiers surfaces the bank change, which stays unreleasable
    did = docs["X02"]["id"]
    st = client.post(f"/api/documents/{did}/corrections", json={"changes": {
        "bank_iban": LABELS["X02"]["expected"]["bank_iban"], "bank_swift": LABELS["X02"]["expected"]["bank_swift"]}}).json()
    assert st["current"]["route"] == "hold_bank"
    r = client.post(f"/api/documents/{did}/decision", json={"action": "approve_post", "note": "verified"})
    assert r.status_code == 409
