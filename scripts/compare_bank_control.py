"""Controlled bank-control comparison: the SAME invoices and the SAME mocked model omissions, routed by the rules
in one checkout of this repository. MOCKED model output; says nothing about real-model extraction accuracy.

    python scripts/compare_bank_control.py <checkout_root> [--oracle-dev]

Run it once against a rules-v1 checkout (commit 61fd14f) and once against the frozen rules-v2 checkout
(tag eval-freeze-1), e.g. with `git worktree add`. Prints one JSON line per scenario. No network, no model call.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
os.chdir(root)
for k in ("OPENAI_API_KEY", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
    os.environ[k] = ""
os.environ["LIVE_CALLS_ENABLED"] = "false"
sys.path.insert(0, str(root))

from tests.helpers import LABELS, case_doc, codes, run_case  # noqa: E402

try:
    from app.validate import RULES_VERSION
except ImportError:
    RULES_VERSION = "rules-v1 (no RULES_VERSION constant)"

master = next(v for v in case_doc("X02")[1]["vendors"] if v["vendor_id"] == LABELS["X02"]["expected"]["vendor_id"])
SCENARIOS = [
    ("X02 changed bank account, complete extraction", "X02", {}),
    ("X02, model omits IBAN and SWIFT", "X02", dict(bank_iban=None, bank_swift=None)),
    ("X02, model omits IBAN only", "X02", dict(bank_iban=None)),
    ("X02, model omits SWIFT only", "X02", dict(bank_swift=None)),
    ("X02, model returns vendor-master identifiers instead of printed ones", "X02",
     dict(bank_iban=master["iban"], bank_swift=master["swift"])),
    ("H02 legitimate PDF, complete extraction", "H02", {}),
    ("H02, model omits SWIFT", "H02", dict(bank_swift=None)),
    ("H03 legitimate PDF with no printed bank details", "H03", {}),
]
if "--oracle-dev" in sys.argv:
    # every development case with its golden (human-reviewed) values as the mocked model output
    dev = json.loads((root / "evals" / "golden" / "splits.json").read_text(encoding="utf-8"))["dev"]
    for cid in dev:
        r = run_case(cid)
        print(json.dumps(dict(rules=RULES_VERSION, case=cid, route=r.route.value,
                              labelled_route=LABELS[cid]["expected_route"])))
    sys.exit(0)
for name, cid, ov in SCENARIOS:
    r = run_case(cid, **ov)
    bank = sorted(c for c in codes(r) if c.startswith("BANK"))
    print(json.dumps(dict(rules=RULES_VERSION, scenario=name, case=cid, route=r.route.value, bank_findings=bank)))
