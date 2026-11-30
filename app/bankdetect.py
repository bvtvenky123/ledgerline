"""Independent detection of printed bank identifiers in a born-digital PDF's text layer (rules-v2).

Purpose: the model's extraction must not be the only witness to bank details. If the source text shows an
IBAN or SWIFT/BIC that the extraction omitted (fully or partially), code blocks auto-posting.

What it detects (deterministic, no model):
- IBAN: an "IBAN" label (value may follow on the same line), or an unlabelled IBAN-shaped string that passes
  the ISO 13616 mod-97 checksum.
- SWIFT/BIC: a "SWIFT" or "BIC" label (e.g. "SWIFT/BIC:", "BIC code", "SWIFT code"); value parsed when it has
  the 8- or 11-character BIC shape.
A label with no parseable value still counts as "printed" (conservative).

Known limits (documented, not hidden):
- Only PDFs with a text layer. Scanned/image-only PDFs and PNG/JPEG uploads have no source text here;
  those never auto-post under the evidence rule, but a reviewer can still approve them.
- Labels/values split across lines or columns, unusual wording, other languages (e.g. "Kontonummer"),
  or text drawn as vector outlines may be missed.
- Only IBAN and SWIFT/BIC. Domestic account numbers, sort codes, routing numbers or CLABE are not detected
  and the extraction schema has no fields for them.
- Text-layer content can differ from what is visible (e.g. hidden text). Detection reads the text layer, so
  hidden identifiers also trigger it; that errs towards review.
- Tested only against the synthetic generator's single label style ("IBAN: ...", "SWIFT/BIC: ...") plus unit
  tests of other phrasings. It does not cover every real-world layout.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

IBAN_LABEL = re.compile(r"\bIBAN\b", re.I)
SWIFT_LABEL = re.compile(r"\b(?:SWIFT|BIC)\b", re.I)
IBAN_SHAPE = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){10,30}\b")
BIC_SHAPE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?$")


def compact(s: str | None) -> str | None:
    return re.sub(r"[^A-Z0-9]", "", s.upper()) if s else None


def iban_checksum_ok(s: str) -> bool:
    c = compact(s) or ""
    if not 15 <= len(c) <= 34:
        return False
    r = c[4:] + c[:4]
    digits = "".join(str(int(ch, 36)) for ch in r)
    return int(digits) % 97 == 1


@dataclass
class PrintedBank:
    iban_printed: bool = False
    swift_printed: bool = False
    iban_values: list[str] = field(default_factory=list)   # compacted
    swift_values: list[str] = field(default_factory=list)  # compacted


def _iban_value(candidate: str, require_checksum: bool) -> str | None:
    """Trim trailing words a greedy match may have absorbed (e.g. 'please', 'BIC').
    Prefer the longest prefix that passes mod-97; otherwise (labelled values only) drop trailing tokens
    without digits."""
    toks = candidate.split()
    for k in range(len(toks), 0, -1):
        c = " ".join(toks[:k])
        if IBAN_SHAPE.fullmatch(c) and iban_checksum_ok(c):
            return compact(c)
    if require_checksum:
        return None
    while len(toks) > 1 and not re.search(r"\d", toks[-1]):
        toks.pop()
    c = " ".join(toks)
    return compact(c) if IBAN_SHAPE.fullmatch(c) else None


def _after(line: str, m: re.Match) -> str:
    return re.sub(r"^[\s:/#.\-]*(?:(?:SWIFT|BIC|code|no\.?|number)[\s:/#.\-]*)*", "", line[m.end():], flags=re.I)


def detect(text_layer: str | None) -> PrintedBank:
    out = PrintedBank()
    if not text_layer:
        return out
    for line in text_layer.splitlines():
        m = IBAN_LABEL.search(line)
        if m:
            out.iban_printed = True
            v = IBAN_SHAPE.search(_after(line, m).upper())
            val = _iban_value(v.group(0), require_checksum=False) if v else None
            if val:
                out.iban_values.append(val)
        m = SWIFT_LABEL.search(line)
        if m:
            out.swift_printed = True
            tail = _after(line, m).upper()
            tok = re.match(r"([A-Z0-9]{4}\s?[A-Z0-9]{2}\s?[A-Z0-9]{2}(?:\s?[A-Z0-9]{3})?)\b", tail)
            if tok and BIC_SHAPE.match(compact(tok.group(1)) or ""):
                out.swift_values.append(compact(tok.group(1)))
        for v in IBAN_SHAPE.finditer(line.upper()):
            cv = _iban_value(v.group(0), require_checksum=True)
            if cv:
                out.iban_printed = True
                if cv not in out.iban_values:
                    out.iban_values.append(cv)
    return out
