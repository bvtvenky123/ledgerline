"""Read-only Langfuse check for one saved run: for every prediction's trace ID, confirm the root span, the nested
extraction generation with token usage, the processing spans and the evaluation scores. Never prints credentials.
Needs LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_BASE_URL in .env.

    python scripts/verify_langfuse_run.py <run_id>  > evals/runs/<run_id>/langfuse_verification.txt
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import get_settings  # noqa: E402
from langfuse import Langfuse  # noqa: E402


def retry(f):
    last = None
    for i in range(4):
        try:
            return f()
        except Exception as e:  # network timeouts
            last = e
            time.sleep(3 * (i + 1))
    raise last


def main():
    run = ROOT / "evals" / "runs" / sys.argv[1]
    s = get_settings()
    lf = Langfuse(public_key=s.langfuse_public_key.get_secret_value(), secret_key=s.langfuse_secret_key.get_secret_value(),
                  base_url=s.langfuse_base_url, timeout=60)
    preds = [json.loads(l) for l in (run / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    print(f"# Langfuse verification for {sys.argv[1]} (checked {datetime.now(timezone.utc).date()}, read-only API)")
    ok_all = 0
    for p in preds:
        tid = p.get("trace_id")
        if not tid:
            print(f"{p['case_id']}: FAIL no trace id")
            continue
        d = [o if isinstance(o, dict) else o.__dict__ for o in
             retry(lambda: lf.api.observations.get_many(trace_id=tid, fields="core,basic,usage", limit=100).data)]
        root = [x for x in d if x.get("name") == "ledgerline.process" and not x.get("parent_observation_id")]
        gen = [x for x in d if x.get("name") == "extraction"]
        nested = bool(root and gen) and gen[0].get("parent_observation_id") == root[0].get("id")
        usage = bool(gen and gen[0].get("usage_details"))
        spans = sorted({x.get("name") for x in d})
        sc = [x if isinstance(x, dict) else x.__dict__ for x in
              retry(lambda: lf.api.scores.get_many(limit=50, trace_id=tid).data)]
        names = sorted({x.get("name") for x in sc})
        ok = bool(root) and nested and usage and {"field_errors", "routing_correct"} <= set(names)
        ok_all += ok
        print(f"{p['case_id']}: {'PASS' if ok else 'FAIL'} spans={spans} usage={'yes' if usage else 'no'} scores={names}")
    print(f"{ok_all}/{len(preds)} traces PASS")


if __name__ == "__main__":
    main()
