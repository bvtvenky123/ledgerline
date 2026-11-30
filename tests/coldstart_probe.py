"""Cold-start concurrency probe, run in a FRESH interpreter by test_concurrency_coldstart.py.

Mirrors evals.run: several documents processed by a thread pool. The mocked extractor (TESTS ONLY, no
network, no paid call) exercises the openai 3.60 code path that inspects sys.modules['httpx'] - the call
that failed in run 20261130T034742Z. Spans go to an in-memory OTel exporter, never to Langfuse.

Usage: python tests/coldstart_probe.py <warm|cold|leak>   -> prints one JSON object
"""
import concurrent.futures as cf
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# Env overrides any local .env: dummy keys, unroutable host, paid calls off.
os.environ.update(LIVE_CALLS_ENABLED="false", OPENAI_API_KEY="", LANGFUSE_PUBLIC_KEY="pk-lf-test",
                  LANGFUSE_SECRET_KEY="sk-lf-test", LANGFUSE_BASE_URL="http://127.0.0.1:9")

from openai import _httpx2  # noqa: E402  (does not import httpx itself)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

from app import telemetry  # noqa: E402

mode = sys.argv[1]
assert "httpx" not in sys.modules, "probe must start cold"
exporter = InMemorySpanExporter()
telemetry._test_span_exporter = exporter

from tests.helpers import LABELS, case_doc  # noqa: E402
from tests.oracle import oracle_extraction  # noqa: E402
from app.extract import MockExtractor  # noqa: E402
from app.pipeline import process  # noqa: E402

CASES = ["H02", "X02", "H04", "X01", "E03", "H05"]
docs = {c: case_doc(c) for c in CASES}


def mock_fn(cid):
    def fn(_doc):
        _httpx2.normalize_httpx_timeout(60.0)  # the exact check that hit a half-imported httpx
        time.sleep(0.05)                       # force overlap between workers
        return oracle_extraction(LABELS[cid])
    return fn


def one(cid):
    doc, fx = docs[cid]
    try:
        r = process(doc, fx, MockExtractor(mock_fn(cid)), case_ref=cid)
        return dict(case=cid, route=r.route.value, trace_id=r.trace_id,
                    error=next((f.message for f in r.findings if f.code in
                                ("EXTRACTION_FAILED", "PIPELINE_ERROR", "INVALID_SCHEMA")), None))
    except Exception as e:
        return dict(case=cid, route="exception", trace_id=None, error=f"{type(e).__name__}: {e}")


outer_trace = None
if mode == "warm":
    telemetry.warm_up()
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(telemetry.isolated(one), CASES))
elif mode == "cold":  # no warm-up: the lock alone must still give every worker a client
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        results = list(ex.map(telemetry.isolated(one), CASES))
elif mode == "leak":  # a span left current on this thread must not become the document's parent
    telemetry.warm_up()
    with telemetry.span("unrelated_outer"):
        outer_trace = telemetry.current_trace_id()
        results = [telemetry.isolated(one)(c) for c in CASES[:2]]
else:
    sys.exit("mode?")

telemetry.flush()
spans = [dict(name=s.name, trace_id=format(s.context.trace_id, "032x"), span_id=format(s.context.span_id, "016x"),
              parent=None if s.parent is None else format(s.parent.span_id, "016x"))
         for s in exporter.get_finished_spans()]
print(json.dumps(dict(results=results, spans=spans, outer_trace=outer_trace,
                      telemetry_errors=telemetry.error_count())))
