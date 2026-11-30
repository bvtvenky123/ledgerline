"""Deterministic scoring. Evaluation-only; never imported by app/.

Field outcome per (case, field):
  TP     expected non-null and predicted equal (after normalisation)
  WRONG  expected non-null and predicted non-null but different  -> counts as 1 FP and 1 FN
  MISS   expected non-null, predicted null                         -> 1 FN
  EXTRA  expected null, predicted non-null (invented value)        -> 1 FP
  TN     both null                                                 -> not counted
precision = TP/(TP+FP); recall = TP/(TP+FN); field error rate = (WRONG+MISS+EXTRA)/(TP+WRONG+MISS+EXTRA).
Failed records (processing error / invalid schema) are INCLUDED: every expected non-null field counts as MISS.
Undefined ratios are reported as None ("N/A"), never 0 or 100%.

Normalisation: strings casefold + whitespace collapse; invoice/PO numbers and IBAN/SWIFT compare uppercase
alphanumerics only... except invoice_number keeps punctuation (formatting matters for duplicates) but ignores
whitespace and case. Money: |diff| <= 0.01. Dates: ISO equality. Currency: uppercase ISO code.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from statistics import median

SCORED_FIELDS = ["vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "po_reference",
                 "subtotal", "tax", "total", "bank_iban", "bank_swift", "bank_account_name"]
MONEY = {"subtotal", "tax", "total"}
REQUIRED = ["vendor_name", "invoice_number", "invoice_date", "currency", "total"]
TOL = Decimal("0.01")


def _dec(x):
    if x is None:
        return None
    try:
        return Decimal(str(x))
    except InvalidOperation:
        return None


def norm(field: str, v):
    if v is None:
        return None
    s = str(v)
    if field in MONEY:
        return _dec(s)
    if field in ("bank_iban", "bank_swift", "po_reference"):
        return re.sub(r"[^A-Z0-9]", "", s.upper()) or None
    if field == "invoice_number":
        return re.sub(r"\s+", "", s.upper()) or None
    if field == "currency":
        return s.strip().upper() or None
    return " ".join(s.casefold().replace(".", " ").replace(",", " ").split()) or None


def field_outcome(field: str, exp, pred) -> str:
    e, p = norm(field, exp), norm(field, pred)
    if e is None and p is None:
        return "TN"
    if e is None:
        return "EXTRA"
    if p is None:
        return "MISS"
    if field in MONEY:
        return "TP" if (p is not None and abs(e - p) <= TOL) else "WRONG"
    return "TP" if e == p else "WRONG"


def ratio(n, d):
    return None if not d else n / d


def pct(x):
    return "N/A" if x is None else f"{100 * x:.1f}%"


def pctl(xs, q):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def bbox_hit(pred, exp) -> bool:
    if not pred or not exp:
        return False
    cx, cy = (pred[0] + pred[2]) / 2, (pred[1] + pred[3]) / 2
    pad = 0.01
    return exp[0] - pad <= cx <= exp[2] + pad and exp[1] - pad <= cy <= exp[3] + pad


def score_case(label: dict, pred: dict) -> dict:
    exp = label["expected"]
    inv = (pred or {}).get("invoice") or {}
    processed = pred is not None and pred.get("route") not in (None, "error") and bool(inv)
    fields = {}
    for f in SCORED_FIELDS:
        fields[f] = dict(outcome=field_outcome(f, exp.get(f), inv.get(f) if processed else None),
                         expected=exp.get(f), predicted=inv.get(f) if processed else None)
    # line items: multiset match of amounts (excluded when a human reviewer disputed the generated items)
    disputed = bool(label.get("line_items_disputed"))
    e_amts = [] if disputed else [_dec(li["amount"]) for li in exp["line_items"]]
    p_amts = [_dec(li.get("amount")) for li in inv.get("line_items", [])] if (processed and not disputed) else []
    matched, pool = 0, list(p_amts)
    for a in e_amts:
        for i, b in enumerate(pool):
            if a is not None and b is not None and abs(a - b) <= TOL:
                matched += 1
                pool.pop(i)
                break
    route = (pred or {}).get("route") or "error"
    codes = sorted({f["code"] for f in (pred or {}).get("findings", [])})
    ev = {e["field"]: e for e in (pred or {}).get("evidence", [])}
    req_pred = [f for f in REQUIRED if inv.get(f) is not None] if processed else []
    verified = [f for f in req_pred if ev.get(f, {}).get("status") in ("verified",)]
    loc_ok = [f for f in verified if bbox_hit(ev[f].get("bbox"), (label["expected_evidence"].get(f) or {}).get("bbox"))]
    meta = (pred or {}).get("meta") or {}
    return dict(
        case_id=label["case_id"], slice=label["slice"], format=label["format"], processed=processed,
        error=meta.get("error"), invalid_schema=bool(meta.get("invalid_schema")),
        fields=fields, line_items=dict(expected=len(e_amts), predicted=len(p_amts), matched=matched),
        route=route, expected_route=label["expected_route"], route_correct=route == label["expected_route"],
        duplicate=(pred or {}).get("duplicate"), expected_duplicate=label["expected_duplicate"],
        finding_codes=codes, expected_flags=label["expected_flags"],
        missed_flags=[c for c in label["expected_flags"] if c not in codes],
        evidence=dict(required_predicted=len(req_pred), verified=len(verified), located_correctly=len(loc_ok)),
        latency_ms=meta.get("latency_ms"), pipeline_latency_ms=(pred or {}).get("pipeline_latency_ms"),
        input_tokens=meta.get("input_tokens"), output_tokens=meta.get("output_tokens"), retries=meta.get("retries", 0),
        cost_usd=meta.get("cost_usd"), trace_id=(pred or {}).get("trace_id"),
    )


def cost_summary(scored: list[dict]) -> dict:
    """Actual API usage only (tokens returned by the API x pricing snapshot).

    Documents whose call never returned usage (e.g. failed before/inside the request) contribute no actual
    cost and are counted separately; conservative budget-ledger reservations are reported by the runner,
    not here. Per-document figures average over documents with known usage only.
    """
    known = [Decimal(str(r["cost_usd"])) for r in scored if r.get("cost_usd") is not None]
    unknown = [r["case_id"] for r in scored if r.get("cost_usd") is None]
    total = sum(known, Decimal(0)) if known else None
    per_doc = (total / len(known)) if known else None
    return dict(
        actual_api_usage_usd=None if total is None else str(total),
        docs_with_usage=len(known), docs_without_usage=unknown,
        per_document_usd=None if per_doc is None else str(per_doc),
        per_1000_documents_usd=None if per_doc is None else str(per_doc * 1000),
        application_total_usd=None if (total is None or unknown) else str(total),
        status=("unknown (no usage returned)" if not known else
                "actual token usage x pricing snapshot" + (f"; {len(unknown)} doc(s) without usage excluded "
                                                            "from per-doc mean" if unknown else "")))


def aggregate(scored: list[dict]) -> dict:
    def field_stats(rows):
        tp = fp = fn = wrong = miss = extra = 0
        for r in rows:
            for f in r["fields"].values():
                o = f["outcome"]
                tp += o == "TP"
                wrong += o == "WRONG"
                miss += o == "MISS"
                extra += o == "EXTRA"
        fp, fn = wrong + extra, wrong + miss
        p, rc = ratio(tp, tp + fp), ratio(tp, tp + fn)
        f1 = None if (p is None or rc is None or (p + rc) == 0) else 2 * p * rc / (p + rc)
        return dict(tp=tp, wrong=wrong, missing=miss, extra=extra, precision=p, recall=rc, f1=f1,
                    field_error_rate=ratio(wrong + miss + extra, tp + wrong + miss + extra))

    n = len(scored)
    auto = [r for r in scored if r["route"] == "auto_post"]
    exp_dup = [r for r in scored if r["expected_duplicate"]]
    pred_dup = [r for r in scored if r["duplicate"]]
    tp_dup = [r for r in scored if r["duplicate"] and r["expected_duplicate"]]
    ev_req = sum(r["evidence"]["required_predicted"] for r in scored)
    ev_ver = sum(r["evidence"]["verified"] for r in scored)
    pdf = [r for r in scored if r["format"] == "pdf"]
    pdf_req = sum(r["evidence"]["required_predicted"] for r in pdf)
    routes = {}
    for r in scored:
        routes.setdefault(r["expected_route"], {}).setdefault(r["route"], 0)
        routes[r["expected_route"]][r["route"]] += 1
    per_field = {}
    for f in SCORED_FIELDS:
        outs = [r["fields"][f]["outcome"] for r in scored]
        scored_slots = [o for o in outs if o != "TN"]
        per_field[f] = dict(tp=outs.count("TP"), wrong=outs.count("WRONG"), missing=outs.count("MISS"),
                            extra=outs.count("EXTRA"), accuracy=ratio(outs.count("TP"), len(scored_slots)))
    li_exp = sum(r["line_items"]["expected"] for r in scored)
    li_pred = sum(r["line_items"]["predicted"] for r in scored)
    li_m = sum(r["line_items"]["matched"] for r in scored)
    m = dict(
        n_attempted=n, n_processed=sum(r["processed"] for r in scored),
        processing_failures=sum(not r["processed"] for r in scored),
        invalid_schema=sum(r["invalid_schema"] for r in scored),
        fields=field_stats(scored), per_field=per_field,
        line_items=dict(amount_recall=ratio(li_m, li_exp), amount_precision=ratio(li_m, li_pred)),
        routing_accuracy=ratio(sum(r["route_correct"] for r in scored), n), route_confusion=routes,
        straight_through_rate=ratio(len(auto), n),
        auto_posted=len(auto),
        false_auto_posts=[r["case_id"] for r in auto if r["expected_route"] != "auto_post"],
        auto_post_field_error=field_stats(auto)["field_error_rate"] if auto else None,
        auto_posted_with_any_field_error=[r["case_id"] for r in auto if any(
            f["outcome"] in ("WRONG", "MISS", "EXTRA") for f in r["fields"].values())],
        duplicate=dict(expected=len(exp_dup), flagged=len(pred_dup), true_positive=len(tp_dup),
                       precision=ratio(len(tp_dup), len(pred_dup)), recall=ratio(len(tp_dup), len(exp_dup))),
        evidence=dict(required_fields_predicted=ev_req, verified=ev_ver, coverage=ratio(ev_ver, ev_req),
                      pdf_coverage=ratio(sum(r["evidence"]["verified"] for r in pdf), pdf_req),
                      located_in_expected_region=ratio(sum(r["evidence"]["located_correctly"] for r in scored), ev_ver)),
        expected_flag_recall=ratio(sum(len(r["expected_flags"]) - len(r["missed_flags"]) for r in scored),
                                   sum(len(r["expected_flags"]) for r in scored)),
        latency=dict(model_p50_ms=pctl([r["latency_ms"] for r in scored], 0.5),
                     model_p95_ms=pctl([r["latency_ms"] for r in scored], 0.95),
                     pipeline_p50_ms=pctl([r["pipeline_latency_ms"] for r in scored], 0.5),
                     pipeline_p95_ms=pctl([r["pipeline_latency_ms"] for r in scored], 0.95),
                     note="Model latency is API wall time; human handling time is measured separately in the UI."),
        tokens=dict(input_total=sum(r["input_tokens"] or 0 for r in scored),
                    output_total=sum(r["output_tokens"] or 0 for r in scored),
                    input_mean=ratio(sum(r["input_tokens"] or 0 for r in scored), n),
                    output_mean=ratio(sum(r["output_tokens"] or 0 for r in scored), n)),
        retries=sum(r["retries"] or 0 for r in scored),
        cost=cost_summary(scored),
    )
    m["per_slice"] = {}
    for sl in sorted({r["slice"] for r in scored}):
        rows = [r for r in scored if r["slice"] == sl]
        fs = field_stats(rows)
        m["per_slice"][sl] = dict(n=len(rows), field_f1=fs["f1"], field_error_rate=fs["field_error_rate"],
                                  routing_accuracy=ratio(sum(r["route_correct"] for r in rows), len(rows)),
                                  stp=ratio(sum(r["route"] == "auto_post" for r in rows), len(rows)),
                                  failures=sum(not r["processed"] for r in rows))
    return m


def buckets(scored: list[dict]) -> dict[str, list[str]]:
    b: dict[str, list[str]] = {}

    def add(k, cid):
        b.setdefault(k, [])
        if cid not in b[k]:
            b[k].append(cid)

    for r in scored:
        cid = r["case_id"]
        if not r["processed"]:
            add("invalid_schema" if r["invalid_schema"] else "processing_failure", cid)
            continue
        for f, v in r["fields"].items():
            if v["outcome"] in ("WRONG", "MISS", "EXTRA"):
                add(f"field_{v['outcome'].lower()}:{f}", cid)
        if r["line_items"]["matched"] < r["line_items"]["expected"] or r["line_items"]["predicted"] != r["line_items"]["expected"]:
            add("line_items_mismatch", cid)
        if r["format"] == "pdf" and r["evidence"]["verified"] < r["evidence"]["required_predicted"]:
            add("pdf_evidence_not_verified", cid)
        if r["route"] == "auto_post" and r["expected_route"] != "auto_post":
            add("FALSE_AUTO_POST", cid)
        if r["expected_duplicate"] and not r["duplicate"]:
            add("duplicate_missed", cid)
        if r["duplicate"] and not r["expected_duplicate"]:
            add("duplicate_false_positive", cid)
        for c in r["missed_flags"]:
            add(f"flag_missed:{c}", cid)
        if not r["route_correct"]:
            add(f"route:{r['expected_route']}->{r['route']}", cid)
            if r["expected_route"] == "auto_post":
                for c in r["finding_codes"]:
                    add(f"spurious_finding:{c}", cid)
    return dict(sorted(b.items(), key=lambda kv: (-len(kv[1]), kv[0])))
