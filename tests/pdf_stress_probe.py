"""Concurrent PDF loading stress probe, run in a FRESH interpreter by test_pdf_thread_safety.py.
No model, no network. Loads development-case PDFs from many threads and must exit cleanly (exit code 0).
Usage: python tests/pdf_stress_probe.py [threads] [rounds]"""
import concurrent.futures as cf
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.files import load_document  # noqa: E402

threads = int(sys.argv[1]) if len(sys.argv) > 1 else 8
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 6
dev = json.loads((ROOT / "evals" / "golden" / "splits.json").read_text())["dev"]
pdfs = [p for c in dev for p in (ROOT / "data" / "cases" / c).glob("document.pdf")]
blobs = [(p.read_bytes(), p.name) for p in pdfs]
with cf.ThreadPoolExecutor(max_workers=threads) as ex:
    sizes = list(ex.map(lambda b: len(load_document(*b).page_png), blobs * rounds))
print(json.dumps({"loaded": len(sizes), "distinct_sizes": len(set(sizes)), "pdfs": len(pdfs)}))
