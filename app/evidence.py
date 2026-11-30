"""Evidence grounding.

Born-digital PDF: the model's quote must be found in the actual PDF text layer AND must be consistent with
the extracted value; the bbox then comes from the PDF text boxes ("verified").
Images: there is no text layer and no OCR in this demo, so the model's region estimate is kept but labelled
"unverified". Unverified required evidence prevents auto-posting (enforced in validate.py).
"""
from __future__ import annotations

import io
import re
from datetime import datetime

import pdfplumber
from rapidfuzz import fuzz

from .files import DocumentInput
from .schemas import DATE_FIELDS, MONEY_FIELDS, EvidenceRecord, ModelExtraction, NormalizedInvoice, to_decimal

DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y",
                "%d-%m-%Y", "%Y/%m/%d"]
NUM_RE = re.compile(r"-?\d[\d.,\s]*\d|-?\d")


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def value_consistent(fld: str, value, quote: str) -> bool:
    if value is None or not quote:
        return False
    if fld in MONEY_FIELDS:
        for tok in NUM_RE.findall(quote):
            d = to_decimal(tok.replace(" ", ""))
            if d is not None and abs(d - value) <= 0.005:
                return True
        return False
    if fld in DATE_FIELDS:
        q = _ws(quote)
        for fmt in DATE_FORMATS:
            for m in re.finditer(r"[\w.,/\- ]{6,20}", q):
                try:
                    if datetime.strptime(m.group(0).strip(), fmt).date().isoformat() == value:
                        return True
                except ValueError:
                    pass
        return value in q
    a = re.sub(r"[\s]", "", str(value)).casefold()
    b = re.sub(r"[\s]", "", quote).casefold()
    return a in b or fuzz.partial_ratio(a, b) >= 92


def _search_pdf(page, quote: str):
    q = _ws(quote)
    candidates = [q] + sorted([_ws(x) for x in quote.splitlines() if _ws(x)], key=len, reverse=True)
    for cand in candidates:
        if len(cand) < 2:
            continue
        try:
            hits = page.search(cand, regex=False, case=True, return_chars=False)
        except Exception:
            hits = []
        if hits:
            return cand, hits[0]
    return None, None


def ground(doc: DocumentInput, ext: ModelExtraction, inv: NormalizedInvoice) -> list[EvidenceRecord]:
    ev_by_field: dict[str, list] = {}
    for e in ext.evidence:
        ev_by_field.setdefault(e.field, []).append(e)
    records: list[EvidenceRecord] = []
    fields = [f for f in ev_fields() if getattr(inv, f) is not None]
    if doc.media_type == "application/pdf" and doc.has_text_layer:
        with pdfplumber.open(io.BytesIO(doc.data)) as pdf:
            page = pdf.pages[0]
            W, H = float(page.width), float(page.height)
            for f in fields:
                val = getattr(inv, f)
                cands = ev_by_field.get(f, [])
                rec = EvidenceRecord(field=f, quote=None, status="missing", method="none")
                for e in cands:
                    found, hit = _search_pdf(page, e.quote)
                    if hit and value_consistent(f, val, found):
                        rec = EvidenceRecord(field=f, quote=found, status="verified", method="pdf_text_layer",
                                             bbox=[round(hit["x0"] / W, 4), round(hit["top"] / H, 4),
                                                   round(hit["x1"] / W, 4), round(hit["bottom"] / H, 4)])
                        break
                    rec = EvidenceRecord(field=f, quote=e.quote, status="not_found", method="pdf_text_layer",
                                         bbox=e.bbox)
                records.append(rec)
    else:
        for f in fields:
            cands = ev_by_field.get(f, [])
            if cands:
                e = cands[0]
                records.append(EvidenceRecord(field=f, quote=e.quote, bbox=e.bbox, status="unverified",
                                              method="model_estimate_image"))
            else:
                records.append(EvidenceRecord(field=f, quote=None, status="missing", method="none"))
    return records


def ev_fields() -> list[str]:
    return ["vendor_name", "invoice_number", "invoice_date", "due_date", "currency", "po_reference", "subtotal",
            "tax", "total", "bank_iban", "bank_account_name", "bank_swift"]
