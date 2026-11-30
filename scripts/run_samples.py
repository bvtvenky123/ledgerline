"""Process the five sample invoices end to end and write schema-valid outputs.

    python scripts/run_samples.py            # REPLAY: recorded raw model outputs from the saved clean dev run
                                             # (no API key, no cost); validation, duplicate checks, evidence
                                             # matching and routing are recomputed by the current code.
    python scripts/run_samples.py --live     # LIVE: one real OpenAI call per document. Needs OPENAI_API_KEY and
                                             # LIVE_CALLS_ENABLED=true in .env; spend is recorded in the budget ledger.

Outputs: examples/sample5/<mode>/<case_id>.json (one PipelineResult each, re-validated against the Pydantic
schema after writing) and examples/sample5/<mode>/SUMMARY.md. Expected answers (evals/golden) are never read.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import telemetry  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.extract import OpenAIExtractor, ReplayExtractor  # noqa: E402
from app.files import load_document  # noqa: E402
from app.pipeline import process  # noqa: E402
from app.schemas import PipelineResult  # noqa: E402

SAMPLES = json.loads((ROOT / "evals" / "golden" / "splits.json").read_text(encoding="utf-8"))["sample5"]


def main():
    live = "--live" in sys.argv
    s = get_settings()
    if live:
        if not (s.live_calls_enabled and s.openai_api_key):
            sys.exit("Live mode needs OPENAI_API_KEY and LIVE_CALLS_ENABLED=true in .env. "
                     "Run without --live to use recorded outputs.")
        extractor, mode = OpenAIExtractor(kind="samples_live"), "live"
    else:
        ptr = (ROOT / "data" / "replay" / "CURRENT").read_text(encoding="utf-8").strip()
        bundle = json.loads((ROOT / "data" / "replay" / ptr).read_text(encoding="utf-8"))
        extractor, mode = ReplayExtractor(bundle), "replay"
    telemetry.warm_up()
    out_dir = ROOT / "examples" / "sample5" / mode
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for cid in SAMPLES:
        folder = ROOT / "data" / "cases" / cid
        f = next(p for p in folder.iterdir() if p.name.startswith("document"))
        doc = load_document(f.read_bytes(), f.name)
        fixtures = json.loads((folder / "fixtures.json").read_text(encoding="utf-8"))
        res = process(doc, fixtures, extractor, case_ref=cid)
        dest = out_dir / f"{cid}.json"
        dest.write_text(res.model_dump_json(indent=2) + "\n", encoding="utf-8", newline="\n")
        PipelineResult.model_validate_json(dest.read_text(encoding="utf-8"))  # schema check of what was written
        rows.append((cid, f.name, res.route.value, ", ".join(x.code for x in res.findings) or "none",
                     res.meta.source, res.meta.model_id))
        print(f"{cid}: route={res.route.value} findings={rows[-1][3]} source={res.meta.source}")
    telemetry.flush()
    src = ("recorded raw model outputs from run " + extractor.bundle.get("run_id", "?")) if mode == "replay" \
        else "live model calls"
    md = [f"# Five sample invoices ({mode})", "",
          f"Source of model output: {src}. Downstream checks recomputed by the current code. "
          "Synthetic documents. Every JSON file was re-validated against `PipelineResult` after writing.", "",
          "| Case | Document | Route | Findings | Source | Model |", "|---|---|---|---|---|---|"]
    md += [f"| {a} | {b} | {c} | {d} | {e} | {g} |" for a, b, c, d, e, g in rows]
    (out_dir / "SUMMARY.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {len(rows)} schema-valid outputs to {out_dir.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
