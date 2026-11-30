"""Turn a completed human label review (CSV exported by the review page) into a new, frozen label version.

Rules:
- Only rows the reviewer actually decided ("accepted" / "corrected") become HUMAN_REVIEWED.
  "pending" / "unsure" rows keep PENDING_HUMAN_REVIEW and block freezing.
- Corrections are validated (dates ISO, amounts decimal, routes known) and every change is logged
  with the old value, new value, reviewer and note.
- Held-out labels are copied unchanged and stay PENDING (they are not part of this review).
- The source labels file is never modified; the output version file is written once (no overwrite).
- Never consults model predictions.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.schemas import FIELD_NAMES

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "evals" / "golden"
ROUTES = {"auto_post", "review", "hold_bank", "duplicate", "error"}
DATE_FIELDS = {"invoice_date", "due_date"}
MONEY_FIELDS = {"subtotal", "tax", "total"}
DECIDED = {"accepted", "corrected"}


class ReviewError(ValueError):
    pass


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _check_value(field: str, v):
    if v is None:
        return None
    v = str(v).strip()
    if v == "":
        return None
    if field in DATE_FIELDS:
        try:
            date.fromisoformat(v)
        except ValueError:
            raise ReviewError(f"{field}: '{v}' is not a YYYY-MM-DD date")
    if field in MONEY_FIELDS:
        if not re.fullmatch(r"-?\d+(\.\d{1,2})?", v):
            raise ReviewError(f"{field}: '{v}' must be a plain decimal like 1234.56")
        try:
            Decimal(v)
        except InvalidOperation:
            raise ReviewError(f"{field}: '{v}' is not a number")
    if field == "currency" and not re.fullmatch(r"[A-Z]{3}", v):
        raise ReviewError(f"currency: '{v}' must be a 3-letter ISO code")
    return v


def load_review_csv(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    need = {"case_id", "decision", "reviewer", "reviewed_at", "field_corrections_json", "line_items_ok",
            "expected_route", "expected_flags", "notes", "labels_sha256"}
    if not rows or not need <= set(rows[0]):
        raise ReviewError(f"CSV is missing columns: {sorted(need - set(rows[0] if rows else []))}")
    return {r["case_id"]: r for r in rows}


def apply_review(csv_path: Path, src_version: str = "v1", new_version: str = "v1.1",
                 require_complete: bool = True, rationale_edits: list[dict] | None = None,
                 reviewer_profile: str | None = None, split: str = "dev") -> dict:
    """rationale_edits: [{case_id, rationale, requested_by, reason}] - explanatory text only; never changes
    expected values, route or flags. Each edit is logged like any other change."""
    src = GOLD / f"labels_{src_version}.jsonl"
    dst = GOLD / f"labels_{new_version}.jsonl"
    changes_path = GOLD / f"label_changes_{new_version}.jsonl"
    freeze_path = GOLD / f"LABELS_FROZEN_{new_version}.json"
    if dst.exists() or freeze_path.exists():
        raise ReviewError(f"{dst.name} already exists; label versions are immutable. Use a new version name.")
    src_hash = sha256(src)
    labels = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines()]
    sp = json.loads((GOLD / "splits.json").read_text(encoding="utf-8"))
    if split not in ("dev", "heldout"):
        raise ReviewError(f"unknown split {split}")
    dev = set(sp[split])  # the split under review (named `dev` for history; may be held-out)
    review = load_review_csv(csv_path)

    stale = {r["labels_sha256"] for r in review.values() if r["labels_sha256"]} - {src_hash}
    if stale:
        raise ReviewError("The review page was built from a different labels file than the current "
                          f"labels_{src_version}.jsonl. Rebuild the page and re-import the CSV.")
    unknown = set(review) - dev
    if unknown:
        raise ReviewError(f"CSV contains cases outside the {split} split: {sorted(unknown)}")
    missing = sorted(c for c in dev if review.get(c, {}).get("decision") not in DECIDED)
    if require_complete and missing:
        raise ReviewError(f"{len(missing)} {split} case(s) not reviewed yet (pending/unsure): {missing}")

    out, changes = [], []
    now = datetime.now(timezone.utc).isoformat()
    for lab in labels:
        lab = json.loads(json.dumps(lab))
        cid = lab["case_id"]
        r = review.get(cid)
        if cid in dev and r and r["decision"] in DECIDED:
            reviewer = (r["reviewer"] or "").strip()
            if not reviewer:
                raise ReviewError(f"{cid}: reviewer initials missing")
            fc = json.loads(r["field_corrections_json"]) if r["field_corrections_json"].strip() else {}
            bad = set(fc) - set(FIELD_NAMES)
            if bad:
                raise ReviewError(f"{cid}: unknown fields {sorted(bad)}")
            route = r["expected_route"].strip()
            if route not in ROUTES:
                raise ReviewError(f"{cid}: unknown route '{route}'")
            flags = sorted({x.strip() for x in r["expected_flags"].split(",") if x.strip()})
            li_ok = r["line_items_ok"].strip().lower() != "no"
            did_change = bool(fc) or route != lab["expected_route"] or flags != sorted(lab.get("expected_flags") or []) \
                or not li_ok
            if r["decision"] == "accepted" and did_change:
                raise ReviewError(f"{cid}: marked 'accepted' but contains changes")
            if r["decision"] == "corrected" and not r["notes"].strip():
                raise ReviewError(f"{cid}: corrections need a note")
            for f, v in fc.items():
                nv = _check_value(f, v)
                old = lab["expected"].get(f)
                if nv != old:
                    changes.append(dict(case_id=cid, what=f"expected.{f}", old=old, new=nv, reviewer=reviewer,
                                        note=r["notes"], reviewed_at=r["reviewed_at"]))
                    lab["expected"][f] = nv
            if route != lab["expected_route"]:
                changes.append(dict(case_id=cid, what="expected_route", old=lab["expected_route"], new=route,
                                    reviewer=reviewer, note=r["notes"], reviewed_at=r["reviewed_at"]))
                lab["expected_route"] = route
            if flags != sorted(lab.get("expected_flags") or []):
                changes.append(dict(case_id=cid, what="expected_flags", old=lab.get("expected_flags"), new=flags,
                                    reviewer=reviewer, note=r["notes"], reviewed_at=r["reviewed_at"]))
                lab["expected_flags"] = flags
            if not li_ok:
                # Line-item corrections are not editable in the page; the case is flagged and line-item
                # scoring for it is excluded until fixed by hand in a later version.
                changes.append(dict(case_id=cid, what="line_items", old="(generated)", new="DISPUTED",
                                    reviewer=reviewer, note=r["notes"], reviewed_at=r["reviewed_at"]))
                lab["line_items_disputed"] = True
            lab["review_status"] = "HUMAN_REVIEWED"
            lab["review_decision"] = r["decision"]
            lab["reviewer"] = reviewer
            lab["reviewed_at"] = r["reviewed_at"]
            lab["review_notes"] = r["notes"] or None
        else:
            lab["review_status"] = lab.get("review_status") or "PENDING_HUMAN_REVIEW"
        for ed in (rationale_edits or []):
            if ed["case_id"] != cid:
                continue
            if cid not in dev:
                raise ReviewError(f"{cid}: rationale edits are limited to the split under review")
            if ed["rationale"] != lab.get("rationale"):
                changes.append(dict(case_id=cid, what="rationale", old=lab.get("rationale"), new=ed["rationale"],
                                    reviewer=ed["requested_by"], note=ed["reason"], reviewed_at=now))
                lab["rationale"] = ed["rationale"]
        lab["label_version"] = new_version
        lab["derived_from"] = f"labels_{src_version}.jsonl@{src_hash[:16]}"
        out.append(lab)

    dst.write_text("".join(json.dumps(l) + "\n" for l in out), encoding="utf-8", newline="\n")
    changes_path.write_text("".join(json.dumps(c, default=str) + "\n" for c in changes), encoding="utf-8", newline="\n")
    reviewed = [l["case_id"] for l in out if l["review_status"] == "HUMAN_REVIEWED"]
    summary = dict(
        version=new_version, frozen_at=now, source=f"labels_{src_version}.jsonl", source_sha256=src_hash,
        labels_sha256=sha256(dst), changes_file=changes_path.name, changes_sha256=sha256(changes_path),
        review_csv=csv_path.name, review_csv_sha256=sha256(csv_path),
        split=split, split_reviewed=len([c for c in reviewed if c in dev]), split_total=len(dev),
        dev_reviewed=len([c for c in reviewed if c in set(sp["dev"])]), dev_total=len(sp["dev"]),
        heldout_reviewed=len([c for c in reviewed if c in set(sp["heldout"])]), heldout_total=len(sp["heldout"]),
        accepted=sum(1 for l in out if l.get("review_decision") == "accepted"),
        corrected=sum(1 for l in out if l.get("review_decision") == "corrected"),
        n_changes=len(changes),
        other_split_status=("held-out labels copied unchanged" if split == "dev"
                            else "development labels copied unchanged from source version"),
        reviewers=sorted({l["reviewer"] for l in out if l.get("reviewer")}),
        reviewer_profile=reviewer_profile,
        rationale_edits=len([c for c in changes if c["what"] == "rationale"]),
        note=("Reviewed blind to model predictions via the generated review page. Sample-5 cases (H02, H04, "
              "X01, X02, E03) had model results discussed in chat before review." if split == "dev" else
              "Held-out labels reviewed blind via the generated review page. No held-out model run existed "
              "at review time."))
    freeze_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    return summary


def dev_fully_reviewed(version: str, split: str = "dev") -> tuple[bool, list[str]]:
    p = GOLD / f"labels_{version}.jsonl"
    dev = set(json.loads((GOLD / "splits.json").read_text(encoding="utf-8"))[split])
    labs = {l["case_id"]: l for l in map(json.loads, p.read_text(encoding="utf-8").splitlines())}
    pending = sorted(c for c in dev if labs[c].get("review_status") != "HUMAN_REVIEWED")
    frozen = (GOLD / f"LABELS_FROZEN_{version}.json").exists()
    return (not pending and frozen), pending
