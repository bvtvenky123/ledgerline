"""Regression: concurrent PDF loading must not crash the process (PDFium is not thread-safe).
Before the lock, the same probe crashed 3/3 times on Windows (0xC0000374 heap corruption / fail-fast).
Runs in a fresh interpreter; no model, no network."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_concurrent_pdf_loading_exits_cleanly():
    p = subprocess.run([sys.executable, str(ROOT / "tests" / "pdf_stress_probe.py"), "8", "4"], cwd=ROOT,
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, f"exit {p.returncode}: {p.stderr[-500:]}"
    out = json.loads(p.stdout.strip().splitlines()[-1])
    assert out["loaded"] == out["pdfs"] * 4 and out["distinct_sizes"] == out["pdfs"]
