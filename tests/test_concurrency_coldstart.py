"""Regression: concurrent cold start (run 20261130T034742Z lost H02 to a half-imported httpx and X02's
trace to a None telemetry client). Each mode runs in a fresh interpreter so imports are genuinely cold.
MOCKED extraction; no network; spans captured in memory."""
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CHILDREN = {"extraction", "normalize_and_evidence", "validation_duplicates_routing"}


def probe(mode, tmp_path):
    env = dict(os.environ, VAR_DIR=str(tmp_path), PYTHONPATH=str(ROOT))
    p = subprocess.run([sys.executable, str(ROOT / "tests" / "coldstart_probe.py"), mode], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=180)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.strip().splitlines()[-1])


def assert_one_complete_trace_per_document(out):
    res = out["results"]
    assert all(r["error"] is None and r["route"] not in ("error", "exception") for r in res), res
    tids = [r["trace_id"] for r in res]
    assert all(tids), f"document without a trace: {res}"
    assert len(set(tids)) == len(tids), "two documents share a trace"
    by_trace = defaultdict(list)
    for s in out["spans"]:
        by_trace[s["trace_id"]].append(s)
    for tid in tids:
        spans = by_trace[tid]
        roots = [s for s in spans if s["name"] == "ledgerline.process"]
        assert len(roots) == 1, f"{tid}: roots {roots}"
        assert roots[0]["parent"] is None, "document root span must start a new trace"
        kids = {s["name"]: s for s in spans if s["name"] in CHILDREN}
        assert set(kids) == CHILDREN, f"{tid}: missing {CHILDREN - set(kids)}"
        assert all(k["parent"] == roots[0]["span_id"] for k in kids.values()), "child not under its document root"
    pipeline = [s for s in out["spans"] if s["name"] in CHILDREN | {"ledgerline.process"}]
    assert {s["trace_id"] for s in pipeline} == set(tids), "orphan spans in traces with no document root"


@pytest.mark.parametrize("mode", ["warm", "cold"])
def test_concurrent_cold_start_traces_and_no_import_race(mode, tmp_path):
    out = probe(mode, tmp_path)
    assert len(out["results"]) == 6
    assert_one_complete_trace_per_document(out)
    assert out["telemetry_errors"] == 0


def test_stale_context_never_becomes_document_parent(tmp_path):
    out = probe("leak", tmp_path)
    assert out["outer_trace"]
    assert_one_complete_trace_per_document(out)
    assert out["outer_trace"] not in {r["trace_id"] for r in out["results"]}
