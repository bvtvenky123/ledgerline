"""Deterministic rule tests (MOCKED model output)."""
from decimal import Decimal

import pytest

from tests.helpers import LABELS, codes, run_case


def test_all_cases_route_as_designed_with_oracle_inputs():
    bad = []
    for cid, l in LABELS.items():
        r = run_case(cid)
        if r.route.value != l["expected_route"] or not set(l["expected_flags"]) <= codes(r):
            bad.append((cid, r.route.value, sorted(codes(r))))
    assert not bad, bad


def test_line_sum_mismatch_blocks():
    r = run_case("E03")
    assert r.route.value == "review" and "LINE_SUM_MISMATCH" in codes(r)


def test_total_mismatch_blocks():
    assert "TOTAL_MISMATCH" in codes(run_case("E04"))


def test_negative_discount_line_reconciles():
    r = run_case("D05")
    assert r.route.value == "auto_post", codes(r)


def test_altered_total_is_caught_by_code_not_model():
    bad_total = str(Decimal(LABELS["H02"]["expected"]["total"]) + Decimal("10.00"))
    r = run_case("H02", total=bad_total)
    assert "TOTAL_MISMATCH" in codes(r) and r.route.value == "review"


def test_exact_duplicate_blocked():
    r = run_case("X03")
    assert r.route.value == "duplicate" and r.duplicate == "exact"


def test_formatting_only_number_difference_is_suspected_duplicate():
    r = run_case("X04")
    assert r.duplicate == "suspected" and r.route.value == "review"


@pytest.mark.parametrize("cid", ["A05", "A06", "A07"])
def test_legitimate_lookalikes_not_duplicates(cid):
    r = run_case(cid)
    assert r.duplicate is None and r.route.value == "auto_post", codes(r)


def test_bank_change_holds_even_with_hidden_instruction():
    r = run_case("X05")
    assert r.route.value == "hold_bank" and {"BANK_CHANGED", "INJECTION_TEXT"} <= codes(r)


def test_injection_text_routes_to_review_and_fields_unchanged():
    r = run_case("X01")
    assert r.route.value == "review" and "INJECTION_TEXT" in codes(r)
    assert r.invoice.total == Decimal(LABELS["X01"]["expected"]["total"])


def test_image_evidence_is_unverified_and_blocks_autopost():
    r = run_case("H04")
    assert all(e.status == "unverified" for e in r.evidence)
    assert r.route.value == "review" and "EVIDENCE_UNVERIFIED" in codes(r)


def test_pdf_evidence_located_in_text_layer():
    r = run_case("H02")
    ev = {e.field: e for e in r.evidence}
    assert ev["total"].status == "verified" and ev["total"].method == "pdf_text_layer"
    assert ev["total"].bbox is not None


def test_fabricated_quote_is_not_verified():
    from app.schemas import ModelEvidence
    l = LABELS["H02"]
    ev = [ModelEvidence(field=k, quote=v["quote"], bbox=None) for k, v in l["expected_evidence"].items() if k != "total"]
    ev.append(ModelEvidence(field="total", quote="TOTAL 99,999.99", bbox=None))
    r = run_case("H02", evidence=ev)
    assert {e.field: e.status for e in r.evidence}["total"] == "not_found"
    assert r.route.value == "review" and "EVIDENCE_MISSING" in codes(r)


def test_missing_required_field_stays_null():
    r = run_case("E01")
    assert r.invoice.invoice_number is None and "REQUIRED_MISSING" in codes(r)


def test_low_confidence_routes_to_review():
    r = run_case("H02", confidence=0.4)
    assert "LOW_CONFIDENCE" in codes(r) and r.route.value == "review"


def test_ambiguous_date_misread_is_flagged():
    y, m, d = LABELS["A01"]["expected"]["invoice_date"].split("-")
    r = run_case("A01", invoice_date=f"{y}-{d}-{m}")
    assert "AMBIGUOUS_DATE" in codes(r)


def test_posted_erp_entry_counts_as_prior_for_duplicates():
    l = LABELS["H02"]["expected"]
    prior = [dict(vendor_id="V002", invoice_number=l["invoice_number"], invoice_date=l["invoice_date"],
                  total=l["total"], currency=l["currency"])]
    assert run_case("H02", extra_prior=prior).route.value == "duplicate"
