"""Label review -> versioned labels. Uses a temp copy of evals/golden; the real files are never touched.
The CSVs here are synthetic test inputs, not a human review."""
import csv
import hashlib
import json
import shutil
from pathlib import Path

import pytest

from evals import labels as L

ROOT = Path(__file__).resolve().parent.parent
COLS = ["case_id", "decision", "reviewer", "reviewed_at", "field_corrections_json", "line_items_ok",
        "expected_route", "expected_flags", "notes", "labels_sha256"]


@pytest.fixture
def gold(tmp_path, monkeypatch):
    g = tmp_path / "golden"
    g.mkdir()
    for f in ("labels_v1.jsonl", "splits.json"):
        shutil.copy(ROOT / "evals" / "golden" / f, g / f)
    monkeypatch.setattr(L, "GOLD", g)
    return g


def labs(g, v="v1"):
    return {l["case_id"]: l for l in map(json.loads, (g / f"labels_{v}.jsonl").read_text().splitlines())}


def write_csv(g, tmp_path, overrides=None, decision="accepted"):
    src = g / "labels_v1.jsonl"
    h = hashlib.sha256(src.read_bytes()).hexdigest()
    lb = labs(g)
    dev = json.loads((g / "splits.json").read_text())["dev"]
    p = tmp_path / "review.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for cid in dev:
            row = dict(case_id=cid, decision=decision, reviewer="TT", reviewed_at="2026-11-30T05:00:00Z",
                       field_corrections_json="", line_items_ok="yes", expected_route=lb[cid]["expected_route"],
                       expected_flags=", ".join(lb[cid]["expected_flags"]), notes="", labels_sha256=h)
            row.update((overrides or {}).get(cid, {}))
            w.writerow(row)
    return p


def test_incomplete_review_refused_and_nothing_written(gold, tmp_path):
    p = write_csv(gold, tmp_path, {"H03": dict(decision="unsure"), "D01": dict(decision="pending")})
    with pytest.raises(L.ReviewError, match="2 dev case"):
        L.apply_review(p)
    assert not (gold / "labels_v1.1.jsonl").exists()


def test_unsure_stays_pending_when_partial_allowed(gold, tmp_path):
    p = write_csv(gold, tmp_path, {"H03": dict(decision="unsure")})
    L.apply_review(p, require_complete=False)
    new = labs(gold, "v1.1")
    assert new["H03"]["review_status"] == "PENDING_HUMAN_REVIEW"
    assert new["H11"]["review_status"] == "HUMAN_REVIEWED"
    ok, pending = L.dev_fully_reviewed("v1.1")
    assert not ok and pending == ["H03"]


def test_correction_applied_logged_and_heldout_untouched(gold, tmp_path):
    before = hashlib.sha256((gold / "labels_v1.jsonl").read_bytes()).hexdigest()
    p = write_csv(gold, tmp_path, {"A07": dict(decision="corrected", field_corrections_json='{"total": "999.00"}',
                                               expected_route="review", notes="total misread in label")})
    s = L.apply_review(p)
    new, old = labs(gold, "v1.1"), labs(gold)
    assert new["A07"]["expected"]["total"] == "999.00" and new["A07"]["review_decision"] == "corrected"
    assert all(new[c]["review_status"] == "HUMAN_REVIEWED" for c in json.loads((gold / "splits.json").read_text())["dev"])
    for c in json.loads((gold / "splits.json").read_text())["heldout"]:
        assert new[c]["review_status"] == "PENDING_HUMAN_REVIEW" and new[c]["expected"] == old[c]["expected"]
    ch = [json.loads(l) for l in (gold / "label_changes_v1.1.jsonl").read_text().splitlines()]
    assert any(c["case_id"] == "A07" and c["what"] == "expected.total" and c["new"] == "999.00" for c in ch)
    assert hashlib.sha256((gold / "labels_v1.jsonl").read_bytes()).hexdigest() == before  # source untouched
    assert s["dev_reviewed"] == 30 and L.dev_fully_reviewed("v1.1")[0]
    with pytest.raises(L.ReviewError, match="immutable"):
        L.apply_review(p)


@pytest.mark.parametrize("ov,msg", [
    (dict(decision="accepted", field_corrections_json='{"total": "1.00"}'), "accepted"),
    (dict(decision="corrected", field_corrections_json='{"invoice_date": "30/11/2026"}', notes="x"), "YYYY-MM-DD"),
    (dict(decision="corrected", field_corrections_json='{"total": "1,234.56"}', notes="x"), "plain decimal"),
    (dict(decision="corrected", expected_route="approve", notes="x"), "unknown route"),
    (dict(decision="corrected", field_corrections_json='{"total": "1.00"}', notes=""), "need a note"),
    (dict(reviewer=""), "initials"),
])
def test_invalid_reviews_rejected(gold, tmp_path, ov, msg):
    p = write_csv(gold, tmp_path, {"H02": ov})
    with pytest.raises(L.ReviewError, match=msg):
        L.apply_review(p)


def test_rationale_edit_logged_without_touching_answers(gold, tmp_path):
    p = write_csv(gold, tmp_path)
    s = L.apply_review(p, rationale_edits=[dict(case_id="X03", rationale="new text", requested_by="TT",
                                                reason="test")], reviewer_profile="test profile")
    new, old = labs(gold, "v1.1"), labs(gold)
    assert new["X03"]["rationale"] == "new text"
    assert {k: new["X03"][k] for k in ("expected", "expected_route", "expected_flags")} == \
        {k: old["X03"][k] for k in ("expected", "expected_route", "expected_flags")}
    assert s["rationale_edits"] == 1 and s["reviewer_profile"] == "test profile"


def test_stale_review_page_rejected(gold, tmp_path):
    p = write_csv(gold, tmp_path, {"H02": dict(labels_sha256="0" * 64)})
    with pytest.raises(L.ReviewError, match="different labels file"):
        L.apply_review(p)


def test_review_page_builder_never_reads_predictions():
    src = (ROOT / "scripts" / "build_label_review.py").read_text(encoding="utf-8")
    code = src.split('TEMPLATE = r"""')[0]
    for forbidden in ('"runs"', "RUNS", "predictions.jsonl", "scored.jsonl", "replay"):
        assert forbidden not in code, forbidden


def write_heldout_csv(g, tmp_path, src="labels_v1.jsonl", overrides=None):
    h = hashlib.sha256((g / src).read_bytes()).hexdigest()
    lb = {l["case_id"]: l for l in map(json.loads, (g / src).read_text().splitlines())}
    ids = json.loads((g / "splits.json").read_text())["heldout"]
    p = tmp_path / "review_heldout.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for cid in ids:
            row = dict(case_id=cid, decision="accepted", reviewer="TT", reviewed_at="2026-11-30T05:00:00Z",
                       field_corrections_json="", line_items_ok="yes", expected_route=lb[cid]["expected_route"],
                       expected_flags=", ".join(lb[cid]["expected_flags"]), notes="", labels_sha256=h)
            row.update((overrides or {}).get(cid, {}))
            w.writerow(row)
    return p


def test_heldout_review_flags_unresolved_and_writes_nothing(gold, tmp_path):
    p = write_heldout_csv(gold, tmp_path, overrides={"H06": dict(decision="unsure"), "E08": dict(decision="pending")})
    with pytest.raises(L.ReviewError, match=r"2 heldout case\(s\) not reviewed yet.*E08.*H06"):
        L.apply_review(p, "v1", "v1.2", split="heldout")
    assert not (gold / "labels_v1.2.jsonl").exists()


def test_heldout_review_marks_only_heldout_and_keeps_dev(gold, tmp_path):
    p = write_heldout_csv(gold, tmp_path)
    s = L.apply_review(p, "v1", "v1.2", split="heldout")
    new, old = labs(gold, "v1.2"), labs(gold)
    sp = json.loads((gold / "splits.json").read_text())
    assert s["heldout_reviewed"] == 20 and s["split"] == "heldout"
    assert all(new[c]["review_status"] == "HUMAN_REVIEWED" for c in sp["heldout"])
    assert all(new[c]["expected"] == old[c]["expected"] for c in sp["dev"])
    assert L.dev_fully_reviewed("v1.2", "heldout")[0]
    # a dev case in a held-out CSV is refused
    p2 = write_heldout_csv(gold, tmp_path, overrides={"H06": dict(case_id="H03")})
    with pytest.raises(L.ReviewError):
        L.apply_review(p2, "v1", "v1.3", split="heldout")
