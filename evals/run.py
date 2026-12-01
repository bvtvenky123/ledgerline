"""Ledgerline evaluation CLI (evaluation-only; excluded from the Docker image).

  python -m evals.run estimate --set dev
  python -m evals.run run --set sample5 --live --label v1 --yes
  python -m evals.run run --set dev --live --label v1 --yes
  python -m evals.run freeze --run <dev_run_id>                # freeze dev choices before held-out
  python -m evals.run run --set heldout --live --label final --confirm-heldout --yes
  python -m evals.run rescore --run <run_id>                   # re-score saved predictions (no API calls)
  python -m evals.run judge --run <run_id> --live --yes        # optional LLM judge (separate cost)
  python -m evals.run calibration-sheet --run <dev_run_id>     # 30 dev outputs for blind human scoring
  python -m evals.run agreement --run <dev_run_id> --human evals/review/judge_human_scores.csv
  python -m evals.run compare <run_a> <run_b>
  python -m evals.run export-replay --run <run_id>

The inference step only sees data/ (documents + fixtures). Labels are loaded AFTER predictions are saved.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import telemetry  # noqa: E402
from app.budget import SpendLedger, upper_bound_cost  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.extract import PROMPT_HASH, PROMPT_VERSION, SYSTEM_PROMPT, OpenAIExtractor  # noqa: E402
from app.files import load_document  # noqa: E402
from app.pipeline import PIPELINE_VERSION, process  # noqa: E402
from app.validate import RULES_VERSION  # noqa: E402
from evals import judge as judge_mod  # noqa: E402
from evals.labels import ReviewError, apply_review, dev_fully_reviewed  # noqa: E402
from evals.scoring import aggregate, buckets, cost_summary, pct, score_case  # noqa: E402

RUNS = ROOT / "evals" / "runs"
GOLD = ROOT / "evals" / "golden"
REVIEW = ROOT / "evals" / "review"
FREEZE = ROOT / "evals" / "FROZEN_DEV_CHOICES.json"


# ----------------------------------------------------------------------------- helpers
def splits() -> dict:
    return json.loads((GOLD / "splits.json").read_text(encoding="utf-8"))


def case_ids(which: str) -> list[str]:
    sp = splits()
    return {"sample5": sp["sample5"], "dev": sp["dev"], "heldout": sp["heldout"]}[which]


def load_labels(version: str = "v1") -> dict[str, dict]:
    p = GOLD / f"labels_{version}.jsonl"
    return {l["case_id"]: l for l in map(json.loads, p.read_text(encoding="utf-8").splitlines())}


def code_version() -> dict:
    h = hashlib.sha256()
    for p in sorted((ROOT / "app").rglob("*")):
        if p.is_file() and p.suffix in (".py", ".json"):
            h.update(p.relative_to(ROOT).as_posix().encode())
            h.update(p.read_bytes())
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                             timeout=10).stdout.strip() or None
        dirty = bool(subprocess.run(["git", "status", "--porcelain", "app"], cwd=ROOT, capture_output=True,
                                    text=True, timeout=10).stdout.strip())
    except Exception:
        sha, dirty = None, None
    return {"app_code_hash": h.hexdigest()[:16], "git_commit": sha, "app_dirty": dirty}


def config_snapshot() -> dict:
    s = get_settings()
    return {k: str(getattr(s, k)) for k in (
        "openai_model", "openai_judge_model", "openai_reasoning_effort", "extraction_prompt_version", "max_output_tokens", "max_retries",
        "max_concurrency", "min_model_confidence", "vendor_match_threshold", "invoice_number_dup_threshold",
        "money_tolerance", "budget_ceiling_usd", "openai_timeout_s")}


def case_doc(cid: str):
    d = ROOT / "data" / "cases" / cid
    f = next(p for p in d.iterdir() if p.name.startswith("document"))
    return load_document(f.read_bytes(), f.name), json.loads((d / "fixtures.json").read_text(encoding="utf-8"))


def write_json(p: Path, obj):
    p.write_text(json.dumps(obj, indent=2, default=str), encoding="utf-8")


def file_hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def estimate(ids: list[str]) -> Decimal:
    s = get_settings()
    total = Decimal(0)
    for cid in ids:
        doc, _ = case_doc(cid)
        total += upper_bound_cost(s.openai_model, len(doc.text_layer or ""), s.max_output_tokens) * (1 + s.max_retries)
    return total


def observed_mean_cost() -> Decimal | None:
    vals = []
    for m in RUNS.glob("*/metrics.json"):
        c = json.loads(m.read_text()).get("cost", {}).get("per_document_usd")
        if c:
            vals.append(Decimal(c))
    return (sum(vals) / len(vals)) if vals else None


# ----------------------------------------------------------------------------- run
def cmd_run(a):
    s = get_settings()
    ids = case_ids(a.set)
    if getattr(a, "cases", None):
        wanted = [c.strip() for c in a.cases.split(",") if c.strip()]
        bad = [c for c in wanted if c not in ids]
        if bad:
            sys.exit(f"--cases must be members of set {a.set}: {bad}")
        ids = wanted
    if a.set == "heldout":
        if not a.confirm_heldout:
            sys.exit("Held-out evaluation requires --confirm-heldout (run only after dev choices are frozen).")
        if not FREEZE.exists():
            sys.exit("No frozen dev choices. Run `freeze --run <dev_run>` first.")
        fz = json.loads(FREEZE.read_text())
        cv = code_version()
        if fz["prompt_hash"] != PROMPT_HASH or fz["app_code_hash"] != cv["app_code_hash"]:
            sys.exit("Code or prompt changed since freeze; held-out run refused. Re-freeze explicitly (and disclose).")
    if not (GOLD / f"labels_{a.labels}.jsonl").exists():
        sys.exit(f"Labels version {a.labels} not found.")
    if a.set in ("dev", "heldout"):
        ok, pending = dev_fully_reviewed(a.labels, a.set)
        if not ok and not a.allow_unreviewed_labels:
            sys.exit(f"{a.set} evaluation needs human-reviewed, frozen labels. labels_{a.labels}: "
                     f"{len(pending)} {a.set} case(s) not reviewed or version not frozen: {pending}. "
                     "Complete the label review and run apply-label-review first.")
    if not a.live:
        sys.exit("Evaluation requires real model calls: pass --live (and LIVE_CALLS_ENABLED=true). "
                 "Offline rule tests live in tests/ and are mocked.")
    ub = estimate(ids)
    led = SpendLedger()
    print(f"Cases: {len(ids)}  model={s.openai_model}  prompt={PROMPT_VERSION}/{PROMPT_HASH}")
    print(f"Upper-bound cost (incl. retries): ${ub:.4f}; observed mean/doc so far: {observed_mean_cost() or 'n/a'}")
    print(f"Ledger: spent/reserved ${led.spent():.4f} of ceiling ${led.ceiling}")
    if led.spent() + ub > led.ceiling:
        sys.exit("Upper-bound estimate would exceed the budget ceiling; not starting.")
    if not a.yes:
        sys.exit("Re-run with --yes to spend.")
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}_{a.set}_{a.label}"
    out = RUNS / run_id
    out.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    sp = splits()
    ledger_before = led.spent()
    manifest = dict(run_id=run_id, label=a.label, split=a.set, case_ids=ids,
                    case_subset=bool(getattr(a, "cases", None)), started_at=started,
                    model_id=s.openai_model, prompt_version=PROMPT_VERSION, prompt_hash=PROMPT_HASH,
                    pipeline_version=PIPELINE_VERSION, rules_version=RULES_VERSION, dataset_hash=sp["dataset_hash"],
                    labels_file=f"labels_{a.labels}.jsonl", labels_hash=file_hash(GOLD / f"labels_{a.labels}.jsonl"),
                    code_version=code_version(), config=config_snapshot(), langfuse_enabled=s.langfuse_enabled,
                    heldout_notice=("Held-out run after freeze." if a.set == "heldout" else None))
    (out / "prompt.txt").write_text(SYSTEM_PROMPT, encoding="utf-8")
    write_json(out / "manifest.json", manifest)

    extractor = OpenAIExtractor(ledger=led, kind=f"eval_{a.set}")

    def one(cid):
        try:
            doc, fx = case_doc(cid)
            r = process(doc, fx, extractor, run_ref=run_id, case_ref=cid)
            rec = json.loads(r.model_dump_json())
        except Exception as e:  # never silently drop
            rec = dict(route="error", invoice=None, findings=[dict(code="HARNESS_ERROR", severity="block",
                                                                   message=f"{type(e).__name__}: {e}")],
                       meta=dict(error=f"{type(e).__name__}: {str(e)[:300]}"))
        rec["case_id"] = cid
        print(f"  {cid}: {rec.get('route')}  {(rec.get('meta') or {}).get('latency_ms') or 0:.0f} ms", flush=True)
        return rec

    telemetry.warm_up()  # main thread: no first-time imports/init inside workers
    with cf.ThreadPoolExecutor(max_workers=s.max_concurrency) as ex:
        preds = list(ex.map(telemetry.isolated(one), ids))
    telemetry.flush()
    with (out / "predictions.jsonl").open("w", encoding="utf-8") as f:
        for p in preds:
            f.write(json.dumps(p, default=str) + "\n")
    manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
    manifest["budget_ledger"] = dict(
        charged_this_run_usd=str(led.spent() - ledger_before), total_after_usd=str(led.spent()),
        ceiling_usd=str(led.ceiling),
        note="Conservative: calls that returned no usage keep their worst-case reservation as spent. "
             "Actual API usage is in metrics.cost.")
    write_json(out / "manifest.json", manifest)
    score_run(out, push_scores=True, labels_version=a.labels)
    print(f"\nRun saved: {out.relative_to(ROOT)}")


def score_run(out: Path, push_scores: bool = False, labels_version: str = "v1"):
    labels = load_labels(labels_version)
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    scored = [score_case(labels[p["case_id"]], p) for p in preds]
    m = aggregate(scored)
    m["labels"] = dict(version=labels_version, review_status=sorted({labels[p["case_id"]]["review_status"]
                                                                      for p in preds}))
    bk = buckets(scored)
    with (out / "scored.jsonl").open("w", encoding="utf-8") as f:
        for r in scored:
            f.write(json.dumps(r, default=str) + "\n")
    with (out / "failures.jsonl").open("w", encoding="utf-8") as f:
        for r in scored:
            reasons = [k for k, v in bk.items() if r["case_id"] in v]
            if reasons:
                f.write(json.dumps(dict(case_id=r["case_id"], slice=r["slice"], reasons=reasons,
                                        error=r["error"], trace_id=r["trace_id"],
                                        field_errors={k: v for k, v in r["fields"].items()
                                                      if v["outcome"] in ("WRONG", "MISS", "EXTRA")},
                                        route=r["route"], expected_route=r["expected_route"],
                                        findings=r["finding_codes"]), default=str) + "\n")
    m["failure_buckets"] = {k: dict(count=len(v), cases=v) for k, v in bk.items()}
    write_json(out / "metrics.json", m)
    manifest = json.loads((out / "manifest.json").read_text())
    (out / "report.md").write_text(render_report(manifest, m, scored), encoding="utf-8")
    if push_scores:
        for r in scored:
            if r["trace_id"]:
                n_err = sum(v["outcome"] in ("WRONG", "MISS", "EXTRA") for v in r["fields"].values())
                telemetry.score(r["trace_id"], "routing_correct", 1.0 if r["route_correct"] else 0.0)
                telemetry.score(r["trace_id"], "field_errors", float(n_err), comment=f"labels {labels_version} "
                                f"({'/'.join(m['labels']['review_status'])})")
        telemetry.flush()
    print(summary_line(m))


def summary_line(m):
    return (f"fields P/R/F1 {pct(m['fields']['precision'])}/{pct(m['fields']['recall'])}/{pct(m['fields']['f1'])} | "
            f"field error {pct(m['fields']['field_error_rate'])} | routing {pct(m['routing_accuracy'])} | "
            f"STP {pct(m['straight_through_rate'])} | false auto-posts {len(m['false_auto_posts'])} | "
            f"dup R {pct(m['duplicate']['recall'])} | failures {m['processing_failures']} | "
            f"actual API cost ${m['cost'].get('actual_api_usage_usd') or 'unknown'} "
            f"({m['cost'].get('docs_with_usage', '?')} docs with usage)")


def fmt(x, money=False):
    if x is None:
        return "N/A"
    if money:
        return f"${Decimal(x):.4f}"
    return f"{x:.0f}" if isinstance(x, (int, float)) else str(x)


def render_report(man, m, scored) -> str:
    L = [f"# Run {man['run_id']}", "",
         f"- Split: **{man['split']}** ({m['n_attempted']} cases) | labels {m['labels']['version']} "
         f"status: {', '.join(m['labels']['review_status'])}",
         f"- Model `{man['model_id']}` | prompt `{man['prompt_version']}` / `{man['prompt_hash']}` | "
         f"pipeline `{man['pipeline_version']}` | code `{man['code_version']}`",
         f"- Dataset hash `{man['dataset_hash'][:16]}` | labels hash `{man['labels_hash'][:16]}`",
         f"- Started {man['started_at']} | finished {man.get('finished_at')}", "",
         "Synthetic data; small sample. These numbers do not establish production accuracy.", "",
         "## Headline", "", "| Metric | Value |", "|---|---|",
         f"| Field precision / recall / F1 | {pct(m['fields']['precision'])} / {pct(m['fields']['recall'])} / {pct(m['fields']['f1'])} |",
         f"| Field error rate (all) | {pct(m['fields']['field_error_rate'])} |",
         f"| Routing accuracy | {pct(m['routing_accuracy'])} |",
         f"| Straight-through (auto-post) rate | {pct(m['straight_through_rate'])} ({m['auto_posted']}/{m['n_attempted']}) |",
         f"| Field error among auto-posted | {pct(m['auto_post_field_error'])} |",
         f"| False auto-posts | {len(m['false_auto_posts'])} {m['false_auto_posts']} |",
         f"| Duplicate precision / recall | {pct(m['duplicate']['precision'])} / {pct(m['duplicate']['recall'])} "
         f"(expected {m['duplicate']['expected']}, flagged {m['duplicate']['flagged']}) |",
         f"| Expected-flag recall | {pct(m['expected_flag_recall'])} |",
         f"| Evidence coverage (required, verified) | {pct(m['evidence']['coverage'])}; PDF only {pct(m['evidence']['pdf_coverage'])} |",
         f"| Verified evidence in expected region | {pct(m['evidence']['located_in_expected_region'])} |",
         f"| Line-item amount recall / precision | {pct(m['line_items']['amount_recall'])} / {pct(m['line_items']['amount_precision'])} |",
         f"| Processing failures / invalid schema | {m['processing_failures']} / {m['invalid_schema']} |",
         f"| Model latency p50 / p95 | {fmt(m['latency']['model_p50_ms'])} / {fmt(m['latency']['model_p95_ms'])} ms |",
         f"| End-to-end pipeline latency p50 / p95 | {fmt(m['latency']['pipeline_p50_ms'])} / {fmt(m['latency']['pipeline_p95_ms'])} ms |",
         f"| Tokens in / out (mean) | {fmt(m['tokens']['input_mean'])} / {fmt(m['tokens']['output_mean'])} |",
         f"| Retries | {m['retries']} |",
         f"| Actual API usage (app) total / per doc / per 1,000 | {fmt(m['cost'].get('actual_api_usage_usd'), True)} / "
         f"{fmt(m['cost']['per_document_usd'], True)} / {fmt(m['cost']['per_1000_documents_usd'], True)} ({m['cost']['status']}) |",
         f"| Budget ledger charged this run (incl. kept reservations) | "
         f"{fmt((man.get('budget_ledger') or {}).get('charged_this_run_usd'), True)} |",
         "", "## Per slice", "", "| Slice | n | Field F1 | Field error | Routing | STP | Failures |", "|---|---|---|---|---|---|---|"]
    for sl, v in m["per_slice"].items():
        L.append(f"| {sl} | {v['n']} | {pct(v['field_f1'])} | {pct(v['field_error_rate'])} | "
                 f"{pct(v['routing_accuracy'])} | {pct(v['stp'])} | {v['failures']} |")
    L += ["", "## Per field", "", "| Field | TP | Wrong | Missing | Extra | Accuracy |", "|---|---|---|---|---|---|"]
    for f, v in m["per_field"].items():
        L.append(f"| {f} | {v['tp']} | {v['wrong']} | {v['missing']} | {v['extra']} | {pct(v['accuracy'])} |")
    L += ["", "## Route confusion (expected -> predicted)", ""]
    for e, row in m["route_confusion"].items():
        L.append(f"- {e}: " + ", ".join(f"{k} x{v}" for k, v in row.items()))
    L += ["", "## Failure buckets", "", "| Bucket | Count | Cases |", "|---|---|---|"]
    for k, v in m["failure_buckets"].items():
        L.append(f"| {k} | {v['count']} | {', '.join(v['cases'])} |")
    if not m["failure_buckets"]:
        L.append("| (none observed) | 0 | |")
    L += ["", "## Case detail", "", "| Case | Slice | Expected | Got | Findings | Field errors | Trace |", "|---|---|---|---|---|---|---|"]
    for r in scored:
        errs = [f"{k}({v['outcome']}: exp={v['expected']} got={v['predicted']})" for k, v in r["fields"].items()
                if v["outcome"] in ("WRONG", "MISS", "EXTRA")]
        L.append(f"| {r['case_id']} | {r['slice']} | {r['expected_route']} | {r['route']} | "
                 f"{' '.join(r['finding_codes'])} | {'; '.join(errs) or '-'} | {(r['trace_id'] or '-')[:12]} |")
    return "\n".join(L) + "\n"


def cmd_rescore(a):
    score_run(RUNS / a.run, push_scores=False, labels_version=a.labels)


def cmd_estimate(a):
    ids = case_ids(a.set)
    print(f"{a.set}: {len(ids)} cases, upper bound ${estimate(ids):.4f} (incl. retries); "
          f"observed mean/doc: {observed_mean_cost() or 'n/a'}; ledger spent ${SpendLedger().spent():.4f}")


def cmd_freeze(a):
    out = RUNS / a.run
    man = json.loads((out / "manifest.json").read_text())
    if man["split"] != "dev":
        sys.exit("Freeze from a dev run.")
    cv = code_version()
    if man["prompt_hash"] != PROMPT_HASH or man["code_version"]["app_code_hash"] != cv["app_code_hash"]:
        sys.exit("Current code/prompt differ from that run; freeze must match the run being frozen.")
    write_json(FREEZE, dict(frozen_at=datetime.now(timezone.utc).isoformat(), from_run=a.run,
                            git_commit_of_run=man["code_version"].get("git_commit"),
                            prompt_version=PROMPT_VERSION, prompt_hash=PROMPT_HASH,
                            rules_version=RULES_VERSION, pipeline_version=PIPELINE_VERSION,
                            model_id=man["model_id"], app_code_hash=cv["app_code_hash"],
                            dataset_hash=man["dataset_hash"], dev_labels_file=man["labels_file"],
                            dev_labels_hash=man["labels_hash"], config=config_snapshot(),
                            scope="Evaluation implementation = everything under app/ (hash above) + prompt + "
                                  "config. Later docs/deployment commits must not change app/; the held-out "
                                  "run refuses to start if the app code hash or prompt hash differs."))
    print(f"Frozen dev choices from {a.run}.")


def cmd_compare(a):
    A, B = RUNS / a.a, RUNS / a.b
    ma, mb = (json.loads((x / "metrics.json").read_text()) for x in (A, B))
    sa = {r["case_id"]: r for r in map(json.loads, (A / "scored.jsonl").read_text().splitlines())}
    sb = {r["case_id"]: r for r in map(json.loads, (B / "scored.jsonl").read_text().splitlines())}
    common = sorted(set(sa) & set(sb))
    # Cost recomputed from per-case rows with the current definition, so older runs' saved metrics are
    # compared like-for-like without rewriting them.
    ca, cb = cost_summary(list(sa.values())), cost_summary(list(sb.values()))
    ma, mb = dict(ma, cost=ca), dict(mb, cost=cb)

    def ok(r):
        return r["route_correct"] and not any(v["outcome"] in ("WRONG", "MISS", "EXTRA") for v in r["fields"].values())

    fixed = [c for c in common if not ok(sa[c]) and ok(sb[c])]
    regress = [c for c in common if ok(sa[c]) and not ok(sb[c])]
    rows = [("Cases fully correct (route + all fields)", sum(ok(sa[c]) for c in common), sum(ok(sb[c]) for c in common)),
            ("Field F1", pct(ma["fields"]["f1"]), pct(mb["fields"]["f1"])),
            ("Field error rate", pct(ma["fields"]["field_error_rate"]), pct(mb["fields"]["field_error_rate"])),
            ("Routing accuracy", pct(ma["routing_accuracy"]), pct(mb["routing_accuracy"])),
            ("STP rate", pct(ma["straight_through_rate"]), pct(mb["straight_through_rate"])),
            ("False auto-posts", len(ma["false_auto_posts"]), len(mb["false_auto_posts"])),
            ("Evidence coverage", pct(ma["evidence"]["coverage"]), pct(mb["evidence"]["coverage"])),
            ("Duplicate recall", pct(ma["duplicate"]["recall"]), pct(mb["duplicate"]["recall"])),
            ("Processing failures", ma["processing_failures"], mb["processing_failures"]),
            ("Field error among auto-posted", pct(ma["auto_post_field_error"]), pct(mb["auto_post_field_error"])),
            ("Model p50 / p95 ms", f"{fmt(ma['latency']['model_p50_ms'])} / {fmt(ma['latency']['model_p95_ms'])}",
             f"{fmt(mb['latency']['model_p50_ms'])} / {fmt(mb['latency']['model_p95_ms'])}"),
            ("End-to-end p50 / p95 ms", f"{fmt(ma['latency']['pipeline_p50_ms'])} / {fmt(ma['latency']['pipeline_p95_ms'])}",
             f"{fmt(mb['latency']['pipeline_p50_ms'])} / {fmt(mb['latency']['pipeline_p95_ms'])}"),
            ("Traces recorded", sum(bool(sa[c].get("trace_id")) for c in common),
             sum(bool(sb[c].get("trace_id")) for c in common)),
            ("Actual API usage (USD)", fmt(ca["actual_api_usage_usd"], True), fmt(cb["actual_api_usage_usd"], True)),
            ("Docs with usage / without", f"{ca['docs_with_usage']} / {len(ca['docs_without_usage'])}",
             f"{cb['docs_with_usage']} / {len(cb['docs_without_usage'])}"),
            ("Cost per doc", fmt(ma["cost"]["per_document_usd"], True), fmt(mb["cost"]["per_document_usd"], True)),
            ("Cost per 1,000 docs", fmt(ma["cost"]["per_1000_documents_usd"], True),
             fmt(mb["cost"]["per_1000_documents_usd"], True))]
    L = [f"# Compare {a.a} -> {a.b}", "", f"Common cases: {len(common)}", "", "| Metric | A | B |", "|---|---|---|"]
    L += [f"| {k} | {x} | {y} |" for k, x, y in rows]
    L += ["", f"**Failed in A, passed in B** ({len(fixed)}): {', '.join(fixed) or '-'}",
          f"**Passed in A, failed in B** ({len(regress)}): {', '.join(regress) or '-'}", "",
          "These lists are outcome changes only. They do not attribute a change to any code change; with a "
          "non-deterministic model, a single rerun can pass or fail by chance.", "",
          "Bucket counts (A -> B):", ""]
    keys = sorted(set(ma["failure_buckets"]) | set(mb["failure_buckets"]))
    for k in keys:
        L.append(f"- {k}: {ma['failure_buckets'].get(k, {}).get('count', 0)} -> "
                 f"{mb['failure_buckets'].get(k, {}).get('count', 0)}")
    txt = "\n".join(L) + "\n"
    dest = RUNS / f"compare_{a.a}__{a.b}.md"
    dest.write_text(txt, encoding="utf-8")
    print(txt)
    print(f"Saved {dest.relative_to(ROOT)}")


def cmd_export_replay(a):
    out = RUNS / a.run
    man = json.loads((out / "manifest.json").read_text())
    if man["split"] == "heldout" and not a.allow_heldout:
        sys.exit("Exporting held-out predictions makes them public; pass --allow-heldout deliberately.")
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    recs = [dict(document_sha256=p["document_sha256"], case_id=p["case_id"], raw=p.get("raw_extraction"),
                 meta=p["meta"]) for p in preds if p.get("document_sha256")]
    _st = json.loads((out / "metrics.json").read_text()).get("labels", {}).get("review_status") or []
    _lab = ("labels human-reviewed by one non-specialist reviewer" if _st == ["HUMAN_REVIEWED"]
            else "generated labels pending human review")
    desc = (f"Recorded results from {len(recs)} synthetic cases (saved real run '{man['label']}', "
            f"{man['model_id']}); {_lab}. Not evidence of production accuracy.")
    bundle = dict(run_id=man["run_id"], label=man["label"], split=man["split"], model_id=man["model_id"],
                  description=desc,
                  prompt_hash=man["prompt_hash"], prompt_version=man["prompt_version"],
                  pipeline_version=man["pipeline_version"], code_version=man["code_version"],
                  created_at=man["started_at"], records=recs,
                  notice="Raw model outputs captured from a real run; downstream checks are recomputed by current code.")
    rd = ROOT / "data" / "replay"
    rd.mkdir(parents=True, exist_ok=True)
    name = f"replay_{man['run_id']}.json"
    write_json(rd / name, bundle)
    (rd / "CURRENT").write_text(name, encoding="utf-8")
    m = json.loads((out / "metrics.json").read_text())
    pub = {k: m[k] for k in ("n_attempted", "n_processed", "processing_failures", "invalid_schema", "fields",
                             "routing_accuracy", "straight_through_rate", "auto_posted", "auto_post_field_error",
                             "duplicate", "evidence", "latency", "tokens", "retries", "cost", "per_slice")}
    pub["false_auto_posts"] = len(m["false_auto_posts"])
    # aggregate count only; renamed so no per-case answer-like key ships in the public bundle
    pub["duplicate"] = {("seeded" if k == "expected" else k): v for k, v in m["duplicate"].items()}
    pub["run"] = {k: man[k] for k in ("run_id", "label", "split", "model_id", "prompt_hash", "started_at")}
    statuses = m.get("labels", {}).get("review_status") or ["PENDING_HUMAN_REVIEW"]
    reviewed = statuses == ["HUMAN_REVIEWED"]
    pub["labels_status"] = (f"Labels {m.get('labels', {}).get('version', 'v1')} - "
                            + ("human-reviewed" if reviewed else "generated, PENDING HUMAN REVIEW"))
    pub["caveat"] = (f"Recorded results from {m['n_attempted']} synthetic cases (run '{man['label']}'). Small sample; "
                     + ("labels human-reviewed by one reviewer. " if reviewed else "generated labels pending human review. ")
                     + "Not evidence of production accuracy.")
    for extra in a.also or []:
        mm = json.loads((RUNS / extra / "metrics.json").read_text())
        mman = json.loads((RUNS / extra / "manifest.json").read_text())
        pub.setdefault("other_runs", []).append(dict(run_id=extra, split=mman["split"], label=mman["label"],
                                                     n=mm["n_attempted"], field_f1=mm["fields"]["f1"],
                                                     routing_accuracy=mm["routing_accuracy"],
                                                     stp=mm["straight_through_rate"],
                                                     false_auto_posts=len(mm["false_auto_posts"]),
                                                     cost_per_doc=mm["cost"]["per_document_usd"]))
    write_json(rd / "public_metrics.json", pub)
    print(f"Replay bundle {name} ({len(recs)} records) + public_metrics.json written; CURRENT updated.")


# ----------------------------------------------------------------------------- judge
def cmd_judge(a):
    out = RUNS / a.run
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    preds = [p for p in preds if p.get("invoice")]
    if not a.live:
        sys.exit("Judge requires --live.")
    s = get_settings()
    led = SpendLedger()
    ub = upper_bound_cost(s.openai_judge_model, 16000, s.judge_max_output_tokens) * len(preds)
    print(f"Judge: {len(preds)} outputs, model {s.openai_judge_model}, rubric {judge_mod.RUBRIC_VERSION}, "
          f"upper bound ${ub:.4f}; ledger spent ${led.spent():.4f}/{led.ceiling}")
    if led.spent() + ub > led.ceiling or not a.yes:
        sys.exit("Refusing: over budget or missing --yes.")
    j = judge_mod.Judge(led)
    results = []
    telemetry.warm_up()
    with cf.ThreadPoolExecutor(max_workers=s.max_concurrency) as ex:
        for r in ex.map(telemetry.isolated(lambda p: j.judge(p, *case_doc(p["case_id"]))), preds):
            results.append(r)
            if r.get("trace_id") and r.get("scores"):
                telemetry.score(r["trace_id"], "judge_grounding", float(r["scores"]["grounding"]),
                                comment=f"LLM judge {judge_mod.RUBRIC_VERSION}; uncalibrated")
                telemetry.score(r["trace_id"], "judge_completeness", float(r["scores"]["completeness"]))
    telemetry.flush()
    dest = out / f"judge_{judge_mod.RUBRIC_VERSION}.jsonl"
    with dest.open("x", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, default=str) + "\n")
    costs = [r.get("cost_usd") for r in results]
    known = all(c is not None for c in costs)
    g = [r["scores"]["grounding"] for r in results if r.get("scores")]
    c = [r["scores"]["completeness"] for r in results if r.get("scores")]
    summ = dict(rubric=judge_mod.RUBRIC_VERSION, model=s.openai_judge_model, n=len(results),
                failures=sum(1 for r in results if not r.get("scores")),
                grounding_mean=(sum(g) / len(g)) if g else None, completeness_mean=(sum(c) / len(c)) if c else None,
                judge_cost_usd=str(sum(Decimal(str(x)) for x in costs)) if known else "unknown",
                calibration="UNCALIBRATED (no human ratings yet)")
    summ["prompt_file"] = f"judge_{judge_mod.RUBRIC_VERSION}_prompt.txt"
    (out / summ["prompt_file"]).write_text(
        judge_mod.JUDGE_PROMPT + "\n\n--- POLICY block sent with every case ---\n" + judge_mod.policy_text(),
        encoding="utf-8", newline="\n")
    summ["inputs"] = "explanation, reference data (vendor master, purchase orders, prior invoices, as_of), policy, " \
                     "document text layer, page image"
    write_json(out / f"judge_{judge_mod.RUBRIC_VERSION}_summary.json", summ)
    print(json.dumps(summ, indent=2))


def cmd_calibration_sheet(a):
    out = RUNS / a.run
    man = json.loads((out / "manifest.json").read_text())
    if man["split"] != "dev":
        sys.exit("Judge calibration uses DEV outputs only (held-out stays untouched).")
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    REVIEW.mkdir(parents=True, exist_ok=True)
    dest = REVIEW / f"judge_calibration_{man['run_id']}.csv"
    with dest.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "document", "route", "explanation_and_evidence (what you are scoring)",
                    "human_grounding_1to5", "human_completeness_1to5", "notes"])
        for p in preds:
            doc = next((ROOT / "data" / "cases" / p["case_id"]).glob("document.*"))
            w.writerow([p["case_id"], doc.relative_to(ROOT).as_posix(), p.get("route"),
                        judge_mod.explanation_text(p), "", "", ""])
    print(f"Blind calibration sheet (no judge scores shown): {dest.relative_to(ROOT)}")


def cmd_agreement(a):
    """Human vs LLM-judge agreement on the same outputs. Reports counts, exact/within-1 agreement, mean absolute
    difference, quadratic-weighted kappa and every disagreement. Unrated or invalid rows are listed, never filled."""
    out = RUNS / a.run
    jf = out / f"judge_{judge_mod.RUBRIC_VERSION}.jsonl"
    judged = {r["case_id"]: r for r in map(json.loads, jf.read_text(encoding="utf-8").splitlines()) if r.get("scores")}
    human, unrated, invalid = {}, [], []
    with open(a.human, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            g, c = row.get("human_grounding_1to5", "").strip(), row.get("human_completeness_1to5", "").strip()
            if not g or not c:
                unrated.append(row["case_id"])
                continue
            if g not in "12345" or c not in "12345" or len(g) != 1 or len(c) != 1:
                invalid.append(row["case_id"])
                continue
            human[row["case_id"]] = dict(grounding=int(g), completeness=int(c), notes=row.get("notes") or "",
                                         rater=row.get("rater") or "")
    common = sorted(set(human) & set(judged))
    if not common:
        sys.exit("No usable human ratings: judge scores remain UNCALIBRATED.")

    def qwk(x, y, k=5):
        import itertools
        n = len(x)
        O = [[0] * k for _ in range(k)]
        for i, j in zip(x, y):
            O[i - 1][j - 1] += 1
        hx = [sum(r) for r in O]
        hy = [sum(O[i][j] for i in range(k)) for j in range(k)]
        num = sum(((i - j) ** 2 / (k - 1) ** 2) * O[i][j] for i, j in itertools.product(range(k), range(k)))
        den = sum(((i - j) ** 2 / (k - 1) ** 2) * hx[i] * hy[j] / n for i, j in itertools.product(range(k), range(k)))
        return None if den == 0 else 1 - num / den

    res = dict(run=a.run, rubric=judge_mod.RUBRIC_VERSION, human_csv=Path(a.human).name, n_compared=len(common),
               unrated=sorted(unrated), invalid=sorted(invalid),
               judge_failed_or_missing=sorted(set(human) - set(judged)), dims={}, disagreements=[])
    for dim in ("grounding", "completeness"):
        hs = [human[c][dim] for c in common]
        js = [judged[c]["scores"][dim] for c in common]
        diffs = [abs(h - j) for h, j in zip(hs, js)]
        res["dims"][dim] = dict(exact=f"{sum(d == 0 for d in diffs)}/{len(diffs)}",
                                within_1=f"{sum(d <= 1 for d in diffs)}/{len(diffs)}",
                                mean_abs_diff=round(sum(diffs) / len(diffs), 3),
                                human_mean=round(sum(hs) / len(hs), 2), judge_mean=round(sum(js) / len(js), 2),
                                quadratic_weighted_kappa=(lambda v: None if v is None else round(v, 3))(qwk(hs, js)))
    for c in common:
        h, j = human[c], judged[c]["scores"]
        if h["grounding"] != j["grounding"] or h["completeness"] != j["completeness"]:
            res["disagreements"].append(dict(case_id=c, human=[h["grounding"], h["completeness"]],
                                             judge=[j["grounding"], j["completeness"]], human_notes=h["notes"],
                                             judge_unsupported=j.get("unsupported_claims"),
                                             judge_missing=j.get("missing_points"),
                                             judge_rationale=j.get("rationale")))
    res["rater_profile"] = a.rater_profile
    res["status"] = ("AGREEMENT MEASURED on {} outputs against one rater ({}); small sample, not proof of reliability"
                     .format(len(common), a.rater_profile or "rater profile not stated"))
    write_json(out / f"judge_{judge_mod.RUBRIC_VERSION}_agreement.json", res)
    print(json.dumps(res, indent=2))


def cmd_apply_label_review(a):
    src = Path(a.csv)
    edits = json.loads(Path(a.rationale_edits).read_text(encoding="utf-8")) if a.rationale_edits else None
    try:
        s = apply_review(src, a.from_version, a.to_version, rationale_edits=edits,
                         reviewer_profile=a.reviewer_profile, split=a.split)
    except ReviewError as e:
        sys.exit(f"Label review not applied: {e}")
    # keep the reviewer's completed CSV with the version it produced (immutable record)
    rec = ROOT / "evals" / "review" / f"label_review_{a.split}_{a.to_version}_completed.csv"
    if not rec.exists():
        rec.write_bytes(src.read_bytes())
    print(json.dumps(s, indent=2))
    print(f"Frozen labels_{a.to_version}.jsonl ({s['split_reviewed']}/{s['split_total']} {a.split} cases human-reviewed, "
          f"{s['corrected']} corrected, {s['n_changes']} changes logged).")


def main():
    ap = argparse.ArgumentParser(prog="python -m evals.run")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--set", choices=["sample5", "dev", "heldout"], required=True)
    r.add_argument("--cases", help="comma-separated subset of the set (diagnostic runs)")
    r.add_argument("--label", default="v1")
    r.add_argument("--live", action="store_true")
    r.add_argument("--yes", action="store_true")
    r.add_argument("--confirm-heldout", action="store_true")
    r.add_argument("--labels", default="v1", help="label version to score against (e.g. v1.1)")
    r.add_argument("--allow-unreviewed-labels", action="store_true",
                   help="diagnostics only: allow a dev run against labels that are not fully human-reviewed")
    al = sub.add_parser("apply-label-review")
    al.add_argument("--csv", required=True)
    al.add_argument("--from-version", default="v1")
    al.add_argument("--to-version", default="v1.1")
    al.add_argument("--rationale-edits", help="JSON file: [{case_id, rationale, requested_by, reason}]")
    al.add_argument("--reviewer-profile", help="who reviewed and how (recorded in the freeze file)")
    al.add_argument("--split", choices=["dev", "heldout"], default="dev")
    e = sub.add_parser("estimate")
    e.add_argument("--set", choices=["sample5", "dev", "heldout"], required=True)
    rs = sub.add_parser("rescore")
    rs.add_argument("--run", required=True)
    rs.add_argument("--labels", default="v1")
    fz = sub.add_parser("freeze")
    fz.add_argument("--run", required=True)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    x = sub.add_parser("export-replay")
    x.add_argument("--run", required=True)
    x.add_argument("--allow-heldout", action="store_true")
    x.add_argument("--also", nargs="*")
    j = sub.add_parser("judge")
    j.add_argument("--run", required=True)
    j.add_argument("--live", action="store_true")
    j.add_argument("--yes", action="store_true")
    cs = sub.add_parser("calibration-sheet")
    cs.add_argument("--run", required=True)
    ag = sub.add_parser("agreement")
    ag.add_argument("--run", required=True)
    ag.add_argument("--human", required=True)
    ag.add_argument("--rater-profile", help="who rated and how, e.g. AI-assisted (recorded in the agreement file)")
    a = ap.parse_args()
    {"run": cmd_run, "estimate": cmd_estimate, "rescore": cmd_rescore, "freeze": cmd_freeze, "compare": cmd_compare,
     "export-replay": cmd_export_replay, "judge": cmd_judge, "calibration-sheet": cmd_calibration_sheet,
     "agreement": cmd_agreement, "apply-label-review": cmd_apply_label_review}[a.cmd](a)


if __name__ == "__main__":
    main()
