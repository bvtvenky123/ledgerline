"""Check that the dataset and label hashes recorded in the repo reproduce from the files on disk.

    python scripts/verify_hashes.py

- Every case document's SHA-256 matches data/manifest.json, and the dataset hash matches evals/golden/splits.json.
- labels_v1.1 matches the hash in LABELS_FROZEN_v1.1.json and in the frozen evaluation record.
- labels_v1 (legacy): it was generated with Windows CRLF line endings and its hash was recorded then
  (splits.json labels_v1_hash). Git stores it with LF, so a clean checkout hashes differently. This script
  reports both the on-disk hash and the hash of the same content with CRLF line endings, so the historical
  value can be checked without rewriting the recorded evidence.
Exit code 0 only if every check passes.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "evals" / "golden"


def h(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    ok = True
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    entries = manifest if isinstance(manifest, list) else manifest.get("documents") or manifest.get("cases")
    bad = []
    for m in entries:
        p = ROOT / "data" / "cases" / m["case_id"]
        doc = next(x for x in p.iterdir() if x.name.startswith("document"))
        if h(doc.read_bytes()) != m["sha256"]:
            bad.append(m["case_id"])
    splits = json.loads((GOLD / "splits.json").read_text(encoding="utf-8"))
    ds = h("".join(m["sha256"] for m in entries).encode())
    r = ds == splits["dataset_hash"] and not bad
    ok &= r
    print(f"[{'OK' if r else 'FAIL'}] {len(entries)} documents match manifest; dataset hash {ds[:16]} "
          f"{'==' if ds == splits['dataset_hash'] else '!='} splits.json {splits['dataset_hash'][:16]}"
          + (f"; mismatched: {bad}" if bad else ""))

    v11 = h((GOLD / "labels_v1.1.jsonl").read_bytes())
    frozen = json.loads((GOLD / "LABELS_FROZEN_v1.1.json").read_text(encoding="utf-8"))["labels_sha256"]
    fz = json.loads((ROOT / "evals" / "FROZEN_DEV_CHOICES.json").read_text(encoding="utf-8"))["dev_labels_hash"]
    r = v11 == frozen == fz
    ok &= r
    print(f"[{'OK' if r else 'FAIL'}] labels_v1.1 {v11[:16]} == LABELS_FROZEN_v1.1 {frozen[:16]} == freeze {fz[:16]}")

    for f in sorted(GOLD.glob("LABELS_FROZEN_*.json")):
        if f.name == "LABELS_FROZEN_v1.1.json":
            continue
        v = f.stem.replace("LABELS_FROZEN_", "")
        got = h((GOLD / f"labels_{v}.jsonl").read_bytes())
        want = json.loads(f.read_text(encoding="utf-8"))["labels_sha256"]
        r = got == want
        ok &= r
        print(f"[{'OK' if r else 'FAIL'}] labels_{v} {got[:16]} == {f.name} {want[:16]}")

    raw = (GOLD / "labels_v1.jsonl").read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    rec = splits["labels_v1_hash"]
    r = rec in (h(raw), h(crlf))
    ok &= r
    print(f"[{'OK' if r else 'FAIL'}] labels_v1 (legacy CRLF): recorded {rec[:16]}; on disk {h(raw)[:16]}; "
          f"LF form {h(lf)[:16]}; CRLF form {h(crlf)[:16]}")
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
