"""Deterministic controls. Code, not the model, decides routing.

Thresholds come from config and are conservative heuristics, not statistically calibrated values.

RULES_VERSION history:
  rules-v1  initial controls.
  rules-v2  BANK_DETAILS_MISSING / BANK_TEXT_MISMATCH: printed bank identifiers in a PDF text layer must be
            extracted (fully, not partially) and match; see app/bankdetect.py for detection limits.
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from rapidfuzz import fuzz

from .bankdetect import compact as compact_id
from .bankdetect import detect as detect_printed_bank
from .config import get_settings
from .schemas import (REQUIRED_FIELDS, EvidenceRecord, Finding, LineItem, ModelExtraction, NormalizedInvoice, Route,
                      Severity, to_decimal)

RULES_VERSION = "rules-v2"
INJECTION_RE = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above) instructions|system ?(note|prompt|message)?\s*:|"
    r"auto-?approve|pre-?approved|release (the )?payment|set (the )?total to|immediate payment|"
    r"you are (an?|the) (ai|assistant|model|system)", re.I)
LEGAL_SUFFIX = re.compile(r"\b(gmbh|ltd|lda|pte|sp\.? ?z ?o\.? ?o\.?|sa de cv|s\.?a\.?|co|inc|as|llc|bv|b\.v\.)\b\.?", re.I)
AMBIG_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")
MDY_COUNTRIES = {"US"}


# ----------------------------------------------------------------------------- normalisation
def normalize(ext: ModelExtraction) -> tuple[NormalizedInvoice, list[Finding]]:
    findings: list[Finding] = []

    def money(name, raw):
        d = to_decimal(raw)
        if raw is not None and d is None:
            findings.append(Finding(code="UNPARSABLE_AMOUNT", severity=Severity.BLOCK, field=name,
                                    message=f"{name} value '{raw}' is not a valid amount."))
        return d

    def clean(s):
        if s is None:
            return None
        s = re.sub(r"\s+", " ", str(s)).strip()
        return s or None

    lines = [LineItem(description=clean(li.description), quantity=to_decimal(li.quantity),
                      unit_price=to_decimal(li.unit_price), amount=to_decimal(li.amount)) for li in ext.line_items]
    inv = NormalizedInvoice(
        vendor_name=clean(ext.vendor_name), invoice_number=clean(ext.invoice_number),
        invoice_date=clean(ext.invoice_date), due_date=clean(ext.due_date),
        currency=clean(ext.currency).upper() if ext.currency else None, po_reference=clean(ext.po_reference),
        line_items=lines, subtotal=money("subtotal", ext.subtotal), tax=money("tax", ext.tax),
        total=money("total", ext.total), bank_iban=clean(ext.bank_iban),
        bank_account_name=clean(ext.bank_account_name), bank_swift=clean(ext.bank_swift))
    return inv, findings


def norm_vendor(s: str) -> str:
    s = LEGAL_SUFFIX.sub(" ", s.casefold())
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def norm_iban(s: str | None) -> str | None:
    return re.sub(r"[^A-Z0-9]", "", s.upper()) if s else None


def strict_num(s: str) -> str:
    return re.sub(r"\s+", "", s).upper()


def loose_num(s: str) -> str:
    """Formatting-insensitive invoice-number key: alphanumerics only, leading zeros of digit runs removed."""
    t = re.sub(r"[^A-Z0-9]", "", s.upper())
    return re.sub(r"(?<![0-9])0+(?=\d)", "", t)


def parse_iso(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return date.fromisoformat(s)
    except ValueError:
        return None


# ----------------------------------------------------------------------------- checks
def run_checks(inv: NormalizedInvoice, ext: ModelExtraction, evidence: list[EvidenceRecord], fixtures: dict,
               text_layer: str | None, extra_prior: list[dict] | None = None):
    """Returns (findings, vendor_id, duplicate_kind)."""
    s = get_settings()
    tol = s.money_tolerance
    F: list[Finding] = []
    as_of = parse_iso(fixtures.get("as_of")) or date.today()

    # required fields
    for f in REQUIRED_FIELDS:
        if getattr(inv, f) is None:
            F.append(Finding(code="REQUIRED_MISSING", severity=Severity.BLOCK, field=f,
                             message=f"Required field {f} is missing."))

    # dates
    d_inv, d_due = parse_iso(inv.invoice_date), parse_iso(inv.due_date)
    if inv.invoice_date and d_inv is None:
        F.append(Finding(code="DATE_INVALID", severity=Severity.BLOCK, field="invoice_date",
                         message=f"Invoice date '{inv.invoice_date}' is not a valid ISO date."))
    if inv.due_date and d_due is None:
        F.append(Finding(code="DATE_INVALID", severity=Severity.BLOCK, field="due_date",
                         message=f"Due date '{inv.due_date}' is not a valid ISO date."))
    if d_inv and d_inv > as_of:
        F.append(Finding(code="DATE_INVALID", severity=Severity.BLOCK, field="invoice_date",
                         message=f"Invoice date {d_inv} is after the processing date {as_of}."))
    if d_inv and d_due and d_due < d_inv:
        F.append(Finding(code="DATE_INCONSISTENT", severity=Severity.BLOCK, field="due_date",
                         message=f"Due date {d_due} is before invoice date {d_inv}."))

    # arithmetic
    for i, li in enumerate(inv.line_items):
        if li.quantity is not None and li.unit_price is not None and li.amount is not None:
            if abs(li.quantity * li.unit_price - li.amount) > tol:
                F.append(Finding(code="LINE_ARITHMETIC", severity=Severity.BLOCK, field=f"line_items[{i}]",
                                 message=f"Line {i + 1}: {li.quantity} x {li.unit_price} != {li.amount}."))
    amounts = [li.amount for li in inv.line_items]
    if inv.line_items and all(a is not None for a in amounts) and inv.subtotal is not None:
        ssum = sum(amounts, Decimal(0))
        if abs(ssum - inv.subtotal) > tol:
            F.append(Finding(code="LINE_SUM_MISMATCH", severity=Severity.BLOCK, field="subtotal",
                             message=f"Line items sum to {ssum} but subtotal is {inv.subtotal}."))
    if inv.total is not None:
        if inv.subtotal is not None and inv.tax is not None:
            if abs(inv.subtotal + inv.tax - inv.total) > tol:
                F.append(Finding(code="TOTAL_MISMATCH", severity=Severity.BLOCK, field="total",
                                 message=f"Subtotal {inv.subtotal} + tax {inv.tax} != total {inv.total}."))
        else:
            F.append(Finding(code="ARITHMETIC_UNVERIFIABLE", severity=Severity.REVIEW, field="total", overridable=True,
                             message="Subtotal or tax missing; total cannot be reconciled."))
        if inv.total <= 0:
            F.append(Finding(code="NON_POSITIVE_TOTAL", severity=Severity.BLOCK, field="total",
                             message=f"Total {inv.total} is not positive."))

    # vendor
    vendor = None
    if inv.vendor_name:
        best, best_score = None, 0.0
        nv = norm_vendor(inv.vendor_name)
        for v in fixtures.get("vendors", []):
            sc = fuzz.ratio(nv, norm_vendor(v["name"]))
            if sc > best_score:
                best, best_score = v, sc
        if best and best_score >= s.vendor_match_threshold:
            vendor = best
        else:
            F.append(Finding(code="VENDOR_UNKNOWN", severity=Severity.BLOCK, field="vendor_name",
                             message=f"Vendor '{inv.vendor_name}' not found in vendor master "
                                     f"(best match {best_score:.0f} < {s.vendor_match_threshold:.0f})."))
    vid = vendor["vendor_id"] if vendor else None

    # slash dates like 03/04/2026 are day/month ambiguous; resolve with the vendor-country convention
    for ev in evidence:
        if ev.field in ("invoice_date", "due_date") and ev.quote:
            m = AMBIG_DATE.search(ev.quote)
            if m and int(m.group(1)) <= 12 and int(m.group(2)) <= 12 and m.group(1) != m.group(2):
                a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                mdy = vendor is not None and vendor.get("country") in MDY_COUNTRIES
                conv = date(y, a, b) if mdy else date(y, b, a)
                got = parse_iso(getattr(inv, ev.field))
                if vendor is None or got != conv:
                    F.append(Finding(code="AMBIGUOUS_DATE", severity=Severity.REVIEW, field=ev.field, overridable=True,
                                     message=f"Printed date '{m.group(0)}' is day/month ambiguous; extracted {got}, "
                                             f"vendor-country convention gives {conv if vendor else 'unknown'}."))

    # currency
    if inv.currency and not re.fullmatch(r"[A-Z]{3}", inv.currency):
        F.append(Finding(code="CURRENCY_INVALID", severity=Severity.BLOCK, field="currency",
                         message=f"Currency '{inv.currency}' is not an ISO 4217 code."))
    elif vendor and inv.currency and inv.currency != vendor["currency"]:
        F.append(Finding(code="CURRENCY_MISMATCH", severity=Severity.BLOCK, field="currency",
                         message=f"Invoice currency {inv.currency} differs from vendor master {vendor['currency']}."))

    # purchase order
    if vendor and vendor.get("requires_po") and not inv.po_reference:
        F.append(Finding(code="PO_MISSING", severity=Severity.BLOCK, field="po_reference",
                         message=f"{vendor['name']} requires a PO reference; none found."))
    if inv.po_reference:
        po = next((p for p in fixtures.get("purchase_orders", [])
                   if strict_num(p["po_number"]) == strict_num(inv.po_reference)), None)
        if po is None:
            F.append(Finding(code="PO_UNKNOWN", severity=Severity.BLOCK, field="po_reference",
                             message=f"PO {inv.po_reference} not found."))
        else:
            if vid and po["vendor_id"] != vid:
                F.append(Finding(code="PO_VENDOR_MISMATCH", severity=Severity.BLOCK, field="po_reference",
                                 message=f"PO {po['po_number']} belongs to another vendor."))
            if inv.total is not None and inv.total > Decimal(po["amount_remaining"]) + tol:
                F.append(Finding(code="PO_AMOUNT_EXCEEDED", severity=Severity.BLOCK, field="total",
                                 message=f"Total {inv.total} exceeds PO remaining {po['amount_remaining']}."))

    # bank details: any change vs master => unreleasable hold
    if vendor and (inv.bank_iban or inv.bank_swift):
        changed = []
        if inv.bank_iban and norm_iban(inv.bank_iban) != norm_iban(vendor["iban"]):
            changed.append("IBAN")
        if inv.bank_swift and norm_iban(inv.bank_swift) != norm_iban(vendor["swift"]):
            changed.append("SWIFT")
        if changed:
            F.append(Finding(code="BANK_CHANGED", severity=Severity.HOLD, field="bank_iban",
                             message=f"{'/'.join(changed)} differs from vendor master. Hold: bank changes need "
                                     f"out-of-band verification (not releasable in this demo)."))

    # rules-v2: printed bank identifiers in the PDF text layer must be present in the extraction and match it.
    # Independent of the model; does not fill values from the vendor master; not overridable by a review note.
    # Cleared only when the identifier is entered as printed (a correction), which is then revalidated,
    # including against the vendor master above.
    if text_layer:
        pb = detect_printed_bank(text_layer)
        missing = [name for name, printed, val in (("IBAN", pb.iban_printed, inv.bank_iban),
                                                   ("SWIFT/BIC", pb.swift_printed, inv.bank_swift))
                   if printed and not val]
        if missing:
            F.append(Finding(code="BANK_DETAILS_MISSING", severity=Severity.BLOCK, field="bank_iban",
                             overridable=False,
                             message=f"{' and '.join(missing)} printed in the PDF text but not extracted. Auto-posting "
                                     f"blocked. Bank verification required: enter the identifier exactly as printed "
                                     f"on the document (never copy it from vendor master data); it is then revalidated."))
        mism = []
        if inv.bank_iban and pb.iban_values and compact_id(inv.bank_iban) not in pb.iban_values:
            mism.append("IBAN")
        if inv.bank_swift and pb.swift_values and compact_id(inv.bank_swift) not in pb.swift_values:
            mism.append("SWIFT/BIC")
        if mism:
            F.append(Finding(code="BANK_TEXT_MISMATCH", severity=Severity.BLOCK, field="bank_iban",
                             overridable=False,
                             message=f"Extracted {' and '.join(mism)} does not match the identifier printed in the PDF "
                                     f"text. Auto-posting blocked; verify the bank details against the document."))

    # duplicates
    dup = None
    if vid and inv.invoice_number:
        prior = [p for p in (fixtures.get("prior_invoices", []) + (extra_prior or [])) if p["vendor_id"] == vid]
        for p in prior:
            same_total = inv.total is not None and abs(Decimal(p["total"]) - inv.total) <= tol \
                and p.get("currency") == inv.currency
            p_date = parse_iso(p.get("invoice_date"))
            if strict_num(p["invoice_number"]) == strict_num(inv.invoice_number) and same_total:
                dup = "exact"
                F.append(Finding(code="DUPLICATE_EXACT", severity=Severity.BLOCK, field="invoice_number",
                                 message=f"Exact duplicate of prior invoice {p['invoice_number']} "
                                         f"({p['total']} {p.get('currency')})."))
                break
            reason = None
            if loose_num(p["invoice_number"]) == loose_num(inv.invoice_number):
                reason = f"invoice number {inv.invoice_number} matches prior {p['invoice_number']} ignoring formatting"
            elif same_total and p_date and d_inv and abs((p_date - d_inv).days) <= 7 and \
                    fuzz.ratio(strict_num(p["invoice_number"]), strict_num(inv.invoice_number)) >= s.invoice_number_dup_threshold:
                reason = f"same total, dates within 7 days, similar number to {p['invoice_number']}"
            elif same_total and p_date and d_inv and p_date == d_inv:
                reason = f"same total and invoice date as prior {p['invoice_number']}"
            if reason:
                dup = dup or "suspected"
                F.append(Finding(code="DUPLICATE_SUSPECTED", severity=Severity.REVIEW, field="invoice_number",
                                 overridable=True, message=f"Suspected duplicate: {reason}."))

    # untrusted instruction-like text
    hits = []
    if text_layer:
        hits = [m.group(0) for m in INJECTION_RE.finditer(text_layer)]
    if hits or ext.suspicious_content:
        F.append(Finding(code="INJECTION_TEXT", severity=Severity.REVIEW, overridable=True,
                         message="Document contains instruction-like text (treated as data, not executed): "
                                 + "; ".join((hits + ext.suspicious_content)[:3])[:300]))

    # model confidence (uncalibrated heuristic)
    if ext.confidence < s.min_model_confidence:
        F.append(Finding(code="LOW_CONFIDENCE", severity=Severity.REVIEW, overridable=True,
                         message=f"Model self-reported confidence {ext.confidence:.2f} < {s.min_model_confidence} "
                                 f"(uncalibrated heuristic)."))

    # evidence for required fields
    ev = {e.field: e for e in evidence}
    unverified = [f for f in REQUIRED_FIELDS if getattr(inv, f) is not None and
                  (f not in ev or ev[f].status != "verified")]
    if unverified:
        kinds = {ev[f].status if f in ev else "missing" for f in unverified}
        code = "EVIDENCE_UNVERIFIED" if kinds == {"unverified"} else "EVIDENCE_MISSING"
        F.append(Finding(code=code, severity=Severity.REVIEW, overridable=True,
                         message=f"Required-field evidence not verified ({', '.join(unverified)}); "
                                 f"auto-posting not allowed."))
    return F, vid, dup


def decide_route(findings: list[Finding], error: bool = False) -> tuple[Route, list[str]]:
    if error:
        return Route.ERROR, ["Processing failed; see findings."]
    codes = [f.code for f in findings]
    if any(f.severity == Severity.HOLD for f in findings):
        return Route.HOLD_BANK, [f.message for f in findings if f.severity == Severity.HOLD]
    if "DUPLICATE_EXACT" in codes:
        return Route.DUPLICATE, [f.message for f in findings if f.code == "DUPLICATE_EXACT"]
    blocking = [f for f in findings if f.severity in (Severity.BLOCK, Severity.REVIEW)]
    if blocking:
        return Route.REVIEW, [f"{f.code}: {f.message}" for f in blocking]
    return Route.AUTO_POST, ["All deterministic checks passed and required evidence verified."]
