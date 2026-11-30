"""Conservative spend ledger and pricing.

Every paid call RESERVES an upper-bound estimate before it is made. After the call the reservation is
settled with the actual cost from reported token usage; if usage is unknown (timeout, network error) the
reservation is kept as spent. The ledger is SQLite with BEGIN IMMEDIATE so concurrent workers cannot
overspend. This is an application-side guard, NOT a provider hard cap; also set an OpenAI project budget.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from decimal import Decimal
from pathlib import Path

from .config import get_settings

PRICING = json.loads((Path(__file__).parent / "pricing.json").read_text(encoding="utf-8"))
_lock = threading.Lock()

# Upper-bound input estimate for one page image + prompt + text layer (tokens). Deliberately generous.
EST_IMAGE_TOKENS = 3000
EST_PROMPT_TOKENS = 1500


class BudgetExceeded(RuntimeError):
    pass


class PricingUnknown(RuntimeError):
    pass


def price(model: str) -> dict[str, Decimal] | None:
    p = PRICING["models"].get(model)
    return {k: Decimal(v) for k, v in p.items()} if p else None


def cost_from_usage(model: str, input_tokens: int | None, output_tokens: int | None,
                    cached_tokens: int = 0) -> Decimal | None:
    p = price(model)
    if p is None or input_tokens is None or output_tokens is None:
        return None
    uncached = max(input_tokens - cached_tokens, 0)
    return (Decimal(uncached) * p["input_per_1m"] + Decimal(cached_tokens) * p["cached_input_per_1m"]
            + Decimal(output_tokens) * p["output_per_1m"]) / Decimal(1_000_000)


def upper_bound_cost(model: str, text_chars: int, max_output_tokens: int, images: int = 1) -> Decimal:
    p = price(model)
    if p is None:
        raise PricingUnknown(f"No pricing snapshot for model {model}; refusing paid call.")
    est_in = EST_PROMPT_TOKENS + images * EST_IMAGE_TOKENS + text_chars // 2
    return (Decimal(est_in) * p["input_per_1m"] + Decimal(max_output_tokens) * p["output_per_1m"]) / Decimal(1_000_000)


class SpendLedger:
    def __init__(self, path: Path | None = None, ceiling: Decimal | None = None):
        s = get_settings()
        self.path = path or s.ledger_path
        self.ceiling = ceiling if ceiling is not None else s.budget_ceiling_usd
        with self._conn() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS spend (id INTEGER PRIMARY KEY, ts REAL, kind TEXT, model TEXT,
                         reserved_usd TEXT, actual_usd TEXT, status TEXT, ref TEXT)""")

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        return c

    def spent(self) -> Decimal:
        with self._conn() as c:
            rows = c.execute("SELECT reserved_usd, actual_usd, status FROM spend").fetchall()
        return sum((Decimal(a) if a is not None else Decimal(r) for r, a, st in rows if st != "released"), Decimal(0))

    def reserve(self, amount: Decimal, kind: str, model: str, ref: str = "") -> int:
        with _lock:
            c = self._conn()
            try:
                c.execute("BEGIN IMMEDIATE")
                rows = c.execute("SELECT reserved_usd, actual_usd, status FROM spend").fetchall()
                spent = sum((Decimal(a) if a is not None else Decimal(r) for r, a, st in rows if st != "released"),
                            Decimal(0))
                if spent + amount > self.ceiling:
                    c.execute("ROLLBACK")
                    raise BudgetExceeded(f"Budget ceiling ${self.ceiling} would be exceeded "
                                         f"(spent/reserved ${spent:.4f} + next ${amount:.4f}).")
                cur = c.execute("INSERT INTO spend (ts, kind, model, reserved_usd, actual_usd, status, ref) "
                                "VALUES (?,?,?,?,NULL,'reserved',?)", (time.time(), kind, model, str(amount), ref))
                c.execute("COMMIT")
                return cur.lastrowid
            finally:
                c.close()

    def settle(self, rid: int, actual: Decimal | None):
        """actual=None keeps the full reservation as spent (usage unknown => assume worst case)."""
        with self._conn() as c:
            if actual is None:
                c.execute("UPDATE spend SET status='settled_unknown' WHERE id=?", (rid,))
            else:
                c.execute("UPDATE spend SET actual_usd=?, status='settled' WHERE id=?", (str(actual), rid))

    def count_since(self, kind: str, seconds: float) -> int:
        with self._conn() as c:
            return c.execute("SELECT COUNT(*) FROM spend WHERE kind=? AND ts>=?",
                             (kind, time.time() - seconds)).fetchone()[0]

    def summary(self) -> dict:
        with self._conn() as c:
            rows = c.execute("SELECT kind, COUNT(*), status FROM spend GROUP BY kind, status").fetchall()
        return {"ceiling_usd": str(self.ceiling), "spent_or_reserved_usd": f"{self.spent():.6f}",
                "calls": [dict(kind=k, n=n, status=st) for k, n, st in rows]}
