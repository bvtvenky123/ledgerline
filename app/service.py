"""Application service: seeding, processing (replay/live), review decisions and simulated posting."""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from . import db
from .budget import SpendLedger
from .config import get_settings
from .extract import OpenAIExtractor, ReplayExtractor
from .files import DocumentInput, load_document
from .pipeline import process, revalidate
from .schemas import FIELD_NAMES, Route, Severity

DEMO_CASES = ["H02", "H04", "D03", "A07", "E03", "X01", "X02", "X03"]
EDITABLE = set(FIELD_NAMES)


class ActionRefused(ValueError):
    pass


# ----------------------------------------------------------------------------- replay bundle
def replay_bundle() -> dict | None:
    s = get_settings()
    ptr = s.data_dir / "replay" / "CURRENT"
    if not ptr.exists():
        return None
    f = s.data_dir / "replay" / ptr.read_text().strip()
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def replay_info() -> dict | None:
    b = replay_bundle()
    if not b:
        return None
    info = {k: b.get(k) for k in ("run_id", "label", "model_id", "prompt_hash", "prompt_version", "pipeline_version",
                                  "created_at", "split", "code_version", "description")}
    info["n_records"] = len(b.get("records", []))
    return info


# ----------------------------------------------------------------------------- docs / fixtures
def fixtures_for(case_id: str | None) -> dict:
    s = get_settings()
    p = (s.data_dir / "cases" / case_id / "fixtures.json") if case_id else (s.data_dir / "reference" /
                                                                            "default_fixtures.json")
    return json.loads(p.read_text(encoding="utf-8"))


def doc_input(d: dict) -> DocumentInput:
    p = Path(d["path"])
    return load_document(p.read_bytes(), d["filename"])


def seed(reset: bool = False) -> int:
    s = get_settings()
    if reset:
        db.reset()
    else:
        db.init()
    if db.list_documents():
        return 0
    n = 0
    for cid in DEMO_CASES:
        folder = s.data_dir / "cases" / cid
        f = next(p for p in folder.iterdir() if p.name.startswith("document"))
        doc = load_document(f.read_bytes(), f.name)
        did = db.add_document(cid, f"{cid}-{f.name}", doc.media_type, doc.sha256, f, "seeded")
        run_document(did, mode="replay")
        n += 1
    return n


def run_document(did: str, mode: str = "replay") -> dict:
    d = db.get_document(did)
    doc = doc_input(d)
    fx = fixtures_for(d["case_id"])
    prior = db.postings_as_prior(exclude_doc=did)
    if mode == "live":
        extractor = OpenAIExtractor(kind="live_public")
    else:
        b = replay_bundle()
        if b is None or not ReplayExtractor(b).has(doc.sha256):
            result = {"status": "not_processed", "route": None, "meta": {"source": "replay"},
                      "message": "PENDING: no saved model output for this document. Public demo runs in replay "
                                 "mode; live extraction is disabled or not authorised."}
            db.add_processing(did, "pipeline", result)
            return result
        extractor = ReplayExtractor(b)
    res = process(doc, fx, extractor, extra_prior=prior, run_ref=(replay_info() or {}).get("run_id"),
                  case_ref=d["case_id"])
    out = json.loads(res.model_dump_json())
    out["status"] = "processed"
    db.add_processing(did, "pipeline", out)
    if res.route == Route.AUTO_POST and res.invoice and res.vendor_id:
        posting, created = db.post_to_erp(did, res.vendor_id, res.invoice.invoice_number, res.invoice.invoice_date,
                                          res.invoice.total, res.invoice.currency, posted_by="auto (straight-through)")
        db.add_action(did, "auto_post", "Straight-through: all checks passed.",
                      "posted" if created else "already_posted")
    return out


def live_allowed(token: str | None) -> tuple[bool, str]:
    s = get_settings()
    if not s.live_calls_enabled:
        return False, "Live extraction disabled on this server (replay mode)."
    if not (s.live_demo_token and token and token == s.live_demo_token.get_secret_value()):
        return False, "Live extraction requires a server-side authorisation token."
    led = SpendLedger()
    if led.count_since("live_public", 3600) >= s.live_max_docs_per_hour:
        return False, "Hourly live-request limit reached; serving replay only."
    return True, "ok"


def upload(data: bytes, filename: str, content_type: str | None, token: str | None) -> dict:
    s = get_settings()
    doc = load_document(data, filename, content_type)  # raises FileRejected
    up = s.var_dir / "uploads"
    up.mkdir(parents=True, exist_ok=True)
    ext = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}[doc.media_type]
    path = up / f"{doc.sha256[:24]}{ext}"
    path.write_bytes(data)
    safe_name = "".join(ch for ch in filename if ch.isalnum() or ch in "._- ")[:80] or "upload"
    did = db.add_document(None, safe_name, doc.media_type, doc.sha256, path, "upload")
    ok, why = live_allowed(token)
    if ok:
        try:
            run_document(did, mode="live")
        except Exception as e:  # budget exhausted etc. => visible record, fall back to replay
            db.add_processing(did, "pipeline", {"status": "not_processed", "route": None,
                                                "message": f"Live call not made: {type(e).__name__}: {str(e)[:160]}"})
    else:
        b = replay_bundle()
        if b and ReplayExtractor(b).has(doc.sha256):
            run_document(did, mode="replay")
        else:
            db.add_processing(did, "pipeline", {"status": "not_processed", "route": None,
                                                "message": f"File validated and stored, but not extracted. {why}"})
    return detail(did)


# ----------------------------------------------------------------------------- review
def current_state(did: str) -> dict | None:
    """Original pipeline result + human corrections, revalidated by code."""
    d = db.get_document(did)
    orig = db.latest_processing(did, "pipeline")
    if not orig or orig.get("status") != "processed" or not orig.get("raw_extraction"):
        return None
    corr = db.current_corrections(did)
    if not corr:
        return orig
    doc = doc_input(d)
    inv, evidence, findings, route, reasons, vid, dup = revalidate(
        doc, orig["raw_extraction"], corr, fixtures_for(d["case_id"]), db.postings_as_prior(exclude_doc=did))
    st = dict(orig)
    st.update(invoice=json.loads(inv.model_dump_json()), evidence=[e.model_dump() for e in evidence],
              findings=[json.loads(f.model_dump_json()) for f in findings], route=route.value, route_reasons=reasons,
              vendor_id=vid, duplicate=dup, revalidated_after_corrections=True)
    return st


def correct(did: str, changes: dict) -> dict:
    if db.posting_for(did):
        raise ActionRefused("Already posted (simulated); corrections are closed.")
    st = current_state(did)
    if st is None:
        raise ActionRefused("Document has no extraction to correct.")
    for k, v in changes.items():
        if k not in EDITABLE:
            raise ActionRefused(f"Field {k} is not editable.")
        v = None if v in ("", None) else str(v).strip()
        old = (st.get("invoice") or {}).get(k)
        db.add_correction(did, k, old, v)
    return detail(did)


def decide(did: str, action: str, note: str, handling_seconds: float | None) -> dict:
    st = current_state(did)
    if st is None:
        raise ActionRefused("Nothing to decide: document was not processed.")
    if db.posting_for(did):
        p = db.posting_for(did)
        db.add_action(did, action, note, "already_posted", handling_seconds)
        return detail(did) | {"message": f"Already posted (simulated ERP #{p['id']}); no new entry created."}
    route = st["route"]
    if action == "reject":
        db.add_action(did, "reject", note, "rejected", handling_seconds)
        return detail(did)
    if action != "approve_post":
        raise ActionRefused("Unknown action.")
    if route == Route.HOLD_BANK.value:
        db.add_action(did, action, note, "refused_bank_hold", handling_seconds)
        raise ActionRefused("Bank-detail change hold cannot be released in this demo.")
    if route in (Route.DUPLICATE.value, Route.ERROR.value):
        db.add_action(did, action, note, f"refused_{route}", handling_seconds)
        raise ActionRefused(f"Route '{route}' cannot be posted.")
    blocking = [f for f in st["findings"] if f["severity"] in (Severity.BLOCK.value, Severity.HOLD.value)]
    if blocking:
        db.add_action(did, action, note, "refused_blocking_findings", handling_seconds)
        raise ActionRefused("Blocking findings remain after revalidation: " +
                            ", ".join(sorted({f['code'] for f in blocking})) + ". Correct the data or reject.")
    if route == Route.REVIEW.value and not (note and note.strip()):
        raise ActionRefused("Approving a reviewed document requires a note explaining the override.")
    inv = st["invoice"]
    posting, created = db.post_to_erp(did, st["vendor_id"], inv["invoice_number"], inv["invoice_date"],
                                      Decimal(inv["total"]), inv["currency"], posted_by="human reviewer (demo)")
    db.add_action(did, action, note, "posted" if created else "already_posted", handling_seconds)
    return detail(did)


def detail(did: str) -> dict:
    d = db.get_document(did)
    if d is None:
        raise KeyError(did)
    orig = db.latest_processing(did, "pipeline")
    st = current_state(did)
    return {
        "document": {k: d[k] for k in ("id", "case_id", "filename", "media_type", "sha256", "source", "created_at")},
        "original": orig, "current": st, "corrections": db.corrections(did), "actions": db.actions(did),
        "posting": db.posting_for(did),
    }


def inbox() -> list[dict]:
    out = []
    for d in db.list_documents():
        st = None
        try:
            st = current_state(d["id"])
        except Exception:
            st = None
        orig = db.latest_processing(d["id"], "pipeline") or {}
        posting = db.posting_for(d["id"])
        acts = db.actions(d["id"])
        out.append(dict(id=d["id"], case_id=d["case_id"], filename=d["filename"], media_type=d["media_type"],
                        source=d["source"], status=orig.get("status"), message=orig.get("message"),
                        route=(st or {}).get("route"), mode=(orig.get("meta") or {}).get("source"),
                        posted=bool(posting), last_action=acts[-1]["outcome"] if acts else None,
                        vendor=((st or {}).get("invoice") or {}).get("vendor_name"),
                        total=((st or {}).get("invoice") or {}).get("total"),
                        currency=((st or {}).get("invoice") or {}).get("currency")))
    return out


def operational_counts() -> dict:
    items = inbox()
    routes = {}
    for i in items:
        routes[i["route"] or "not_processed"] = routes.get(i["route"] or "not_processed", 0) + 1
    hs = []
    with db.connect() as c:
        hs = [r[0] for r in c.execute("SELECT handling_seconds FROM review_actions WHERE handling_seconds IS NOT NULL")]
    hs.sort()
    return dict(documents=len(items), routes=routes, posted_simulated=len(db.postings()),
                human_decisions=len(hs),
                human_handling_seconds_median=(hs[len(hs) // 2] if hs else None),
                note="Human handling time is measured in the review UI (open -> decision), separately from model latency.")
