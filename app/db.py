"""SQLite demo state. NOT production durability: local file, and on Render the filesystem is ephemeral
(state is lost on redeploy/restart). Original extraction, human corrections and review actions are
append-only rows; the simulated ERP enforces idempotency with UNIQUE constraints inside a transaction.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from decimal import Decimal

from .config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, case_id TEXT, filename TEXT, media_type TEXT, sha256 TEXT, path TEXT,
  source TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS processing (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT, kind TEXT, result_json TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS corrections (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT, field TEXT, old_value TEXT, new_value TEXT,
  created_at REAL);
CREATE TABLE IF NOT EXISTS review_actions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT, action TEXT, note TEXT, outcome TEXT,
  handling_seconds REAL, created_at REAL);
CREATE TABLE IF NOT EXISTS erp_postings (
  id INTEGER PRIMARY KEY AUTOINCREMENT, idempotency_key TEXT UNIQUE NOT NULL, document_id TEXT UNIQUE NOT NULL,
  vendor_id TEXT, invoice_number TEXT, invoice_date TEXT, total TEXT, currency TEXT, posted_by TEXT,
  simulated INTEGER NOT NULL DEFAULT 1, posted_at REAL);
"""


def connect() -> sqlite3.Connection:
    c = sqlite3.connect(get_settings().db_path, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init():
    with connect() as c:
        c.executescript(SCHEMA)


def reset():
    with connect() as c:
        for t in ("documents", "processing", "corrections", "review_actions", "erp_postings"):
            c.execute(f"DROP TABLE IF EXISTS {t}")
    init()


@contextmanager
def tx():
    c = connect()
    try:
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.execute("COMMIT")
    except Exception:
        c.execute("ROLLBACK")
        raise
    finally:
        c.close()


def add_document(case_id, filename, media_type, sha, path, source) -> str:
    did = uuid.uuid4().hex[:12]
    with connect() as c:
        c.execute("INSERT INTO documents VALUES (?,?,?,?,?,?,?,?)",
                  (did, case_id, filename, media_type, sha, str(path), source, time.time()))
    return did


def add_processing(did: str, kind: str, result: dict):
    with connect() as c:
        c.execute("INSERT INTO processing (document_id, kind, result_json, created_at) VALUES (?,?,?,?)",
                  (did, kind, json.dumps(result, default=str), time.time()))


def latest_processing(did: str, kind: str | None = None) -> dict | None:
    with connect() as c:
        q = "SELECT result_json FROM processing WHERE document_id=?" + (" AND kind=?" if kind else "") + \
            " ORDER BY id DESC LIMIT 1"
        row = c.execute(q, (did, kind) if kind else (did,)).fetchone()
    return json.loads(row[0]) if row else None


def first_processing(did: str) -> dict | None:
    with connect() as c:
        row = c.execute("SELECT result_json FROM processing WHERE document_id=? AND kind='pipeline' "
                        "ORDER BY id ASC LIMIT 1", (did,)).fetchone()
    return json.loads(row[0]) if row else None


def get_document(did: str) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM documents WHERE id=?", (did,)).fetchone()
    return dict(r) if r else None


def list_documents() -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM documents ORDER BY created_at ASC").fetchall()]


def add_correction(did, field, old, new):
    with connect() as c:
        c.execute("INSERT INTO corrections (document_id, field, old_value, new_value, created_at) VALUES (?,?,?,?,?)",
                  (did, field, None if old is None else str(old), None if new is None else str(new), time.time()))


def corrections(did) -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM corrections WHERE document_id=? ORDER BY id", (did,))]


def current_corrections(did) -> dict:
    out = {}
    for r in corrections(did):
        out[r["field"]] = r["new_value"]
    return out


def add_action(did, action, note, outcome, handling_seconds=None):
    with connect() as c:
        c.execute("INSERT INTO review_actions (document_id, action, note, outcome, handling_seconds, created_at) "
                  "VALUES (?,?,?,?,?,?)", (did, action, note, outcome, handling_seconds, time.time()))


def actions(did) -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM review_actions WHERE document_id=? ORDER BY id", (did,))]


# ----------------------------------------------------------------------------- simulated ERP
def idempotency_key(vendor_id: str, invoice_number: str, total: Decimal, currency: str) -> str:
    norm = f"{vendor_id}|{''.join(invoice_number.upper().split())}|{Decimal(total):.2f}|{currency.upper()}"
    return hashlib.sha256(norm.encode()).hexdigest()


def post_to_erp(did: str, vendor_id: str, invoice_number: str, invoice_date: str | None, total: Decimal,
                currency: str, posted_by: str) -> tuple[dict, bool]:
    """SIMULATED posting. Returns (posting, created). A repeat for the same document or the same
    vendor/number/amount/currency returns the existing entry and creates nothing."""
    key = idempotency_key(vendor_id, invoice_number, total, currency)
    with tx() as c:
        existing = c.execute("SELECT * FROM erp_postings WHERE idempotency_key=? OR document_id=?",
                             (key, did)).fetchone()
        if existing:
            return dict(existing), False
        try:
            c.execute("INSERT INTO erp_postings (idempotency_key, document_id, vendor_id, invoice_number, invoice_date,"
                      " total, currency, posted_by, simulated, posted_at) VALUES (?,?,?,?,?,?,?,?,1,?)",
                      (key, did, vendor_id, invoice_number, invoice_date, f"{Decimal(total):.2f}", currency,
                       posted_by, time.time()))
        except sqlite3.IntegrityError:
            row = c.execute("SELECT * FROM erp_postings WHERE idempotency_key=? OR document_id=?",
                            (key, did)).fetchone()
            return dict(row), False
        row = c.execute("SELECT * FROM erp_postings WHERE idempotency_key=?", (key,)).fetchone()
        return dict(row), True


def postings() -> list[dict]:
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM erp_postings ORDER BY id")]


def posting_for(did) -> dict | None:
    with connect() as c:
        r = c.execute("SELECT * FROM erp_postings WHERE document_id=?", (did,)).fetchone()
    return dict(r) if r else None


def postings_as_prior(exclude_doc: str | None = None) -> list[dict]:
    return [dict(vendor_id=p["vendor_id"], invoice_number=p["invoice_number"], invoice_date=p["invoice_date"],
                 total=p["total"], currency=p["currency"], po_reference=None, source="erp_simulated")
            for p in postings() if p["document_id"] != exclude_doc]
