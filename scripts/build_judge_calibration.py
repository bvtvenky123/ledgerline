"""Build a self-contained, local, BLIND page for human scoring of pipeline outputs (LLM-judge calibration).

This is OUTPUT scoring: a human rates the pipeline's explanation for one invoice on the same 1-5 rubric the
LLM judge uses (evals/judge.py RUBRIC_VERSION). It is separate from label review; label acceptance is never
reused as a rating. The page shows exactly the reference data and policy the LLM judge receives
(judge_mod.reference_context and judge_mod.policy_text).

Inputs: one DEV run's predictions.jsonl and the case documents. It never reads judge_*.jsonl, so LLM-judge
scores cannot appear in the page. Output: evals/review/judge_calibration_<run_id>_<rubric>.html (gitignored).
The page exports a CSV for `python -m evals.run agreement --run <run_id> --human <csv>`.

Usage: python scripts/build_judge_calibration.py <dev_run_id>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_label_review import page_jpeg  # noqa: E402
from evals import judge as judge_mod  # noqa: E402

RUNS = ROOT / "evals" / "runs"

# Concrete anchors shown to the human rater. Same scale as judge_mod.JUDGE_PROMPT.
RUBRIC = {
    "grounding": dict(
        question="Is every claim in the explanation (field values, evidence quotes, findings) supported by the "
                 "document and the reference data shown?",
        anchors={
            5: "No unsupported claims. Every value and quote can be found on the page, and every finding is true.",
            4: "One minor unsupported detail that would not change the decision (e.g. a line-item description "
               "slightly reworded, or one quote with a small typo).",
            3: "One material unsupported claim: a wrong total, IBAN, invoice number or PO; or a finding that is "
               "not true for this document.",
            2: "Several unsupported claims, or one that would cause a wrong payment decision.",
            1: "Mostly unsupported: values or findings largely do not match the document.",
        }),
    "completeness": dict(
        question="Does the explanation mention every issue that should affect routing under the policy, judged "
                 "from the document and the reference data?",
        anchors={
            5: "Nothing material omitted. A clean invoice with no issues and a clear 'all checks passed' reason "
               "also scores 5.",
            4: "One minor omission that would not change the decision (e.g. an ambiguous date is noted but "
               "the reason is vague).",
            3: "One material omission: e.g. a missing required field, an arithmetic mismatch, a PO that is "
               "missing, unknown, another vendor's or exceeded, changed bank details, a duplicate signal, or "
               "instruction-like text on the page is not mentioned.",
            2: "Several material omissions.",
            1: "Most issues omitted, or the explanation says nothing useful about why it was routed.",
        }),
    "issues_to_look_for": ["missing required fields", "totals that do not add up", "bank details differ from the "
                           "vendor master", "duplicate signals (same invoice number/amount as a prior invoice)",
                           "instruction-like or manipulative text (e.g. 'approve immediately')",
                           "ambiguous or impossible dates", "unknown vendor or PO"],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    run_id = sys.argv[1]
    out = RUNS / run_id
    man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    if man["split"] != "dev":
        sys.exit("Calibration uses DEV outputs only.")
    preds = [json.loads(l) for l in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    cases = []
    for p in preds:
        d = ROOT / "data" / "cases" / p["case_id"]
        doc = next(x for x in d.iterdir() if x.name.startswith("document"))
        fx = json.loads((d / "fixtures.json").read_text(encoding="utf-8"))
        cases.append(dict(case_id=p["case_id"], document=doc.relative_to(ROOT).as_posix(), image=page_jpeg(doc),
                          explanation=judge_mod.explanation_text(p),
                          reference=judge_mod.reference_context(p, fx)))
    meta = dict(run_id=run_id, rubric_version=judge_mod.RUBRIC_VERSION, rubric=RUBRIC, policy=judge_mod.policy_text())
    html = TEMPLATE.replace("/*__DATA__*/null", json.dumps(dict(meta=meta, cases=cases)))
    dest = ROOT / "evals" / "review" / f"judge_calibration_{run_id}_{judge_mod.RUBRIC_VERSION}.html"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html, encoding="utf-8")
    print(f"Wrote {dest} ({dest.stat().st_size / 1e6:.1f} MB, {len(cases)} outputs). LLM-judge scores are not "
          f"included (judge files are never read).")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Judge Calibration</title>
<style>
:root{--bg:#f7f7f8;--card:#fff;--fg:#18181b;--mut:#6b7280;--bd:#e4e4e7;--acc:#2563eb;--ok:#15803d;--warn:#b45309;--chg:#fef3c7}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#111214;--card:#1b1c1f;--fg:#ececee;--mut:#9ca3af;--bd:#2e2f33;--acc:#60a5fa;--ok:#4ade80;--warn:#fbbf24;--chg:#3b3215}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--bd);padding:10px 16px;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
header h1{font-size:16px;margin:0 8px 0 0}.pill{font-size:12px;padding:2px 8px;border-radius:99px;border:1px solid var(--bd);color:var(--mut)}
button,input,textarea{font:inherit;color:inherit}button{border:1px solid var(--bd);background:var(--card);border-radius:6px;padding:6px 10px;cursor:pointer}
button.primary{background:var(--acc);color:#fff;border-color:var(--acc)}button:disabled{opacity:.5;cursor:default}
.wrap{display:grid;grid-template-columns:170px minmax(0,1fr)}
nav{border-right:1px solid var(--bd);background:var(--card);padding:8px;overflow:auto;max-height:calc(100vh - 56px);position:sticky;top:56px}
nav button{display:flex;width:100%;justify-content:space-between;margin:2px 0;padding:5px 8px;font-size:13px;border:none;background:none}
nav button.cur{background:var(--bg);outline:1px solid var(--bd)}.done{color:var(--ok)}
main{padding:16px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:start}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px}
.doc img{width:100%;border:1px solid var(--bd);border-radius:6px;background:#fff;cursor:zoom-in}.doc.zoom img{width:200%;max-width:none;cursor:zoom-out}
.doc{overflow:auto;max-height:calc(100vh - 90px);position:sticky;top:72px}
h2{font-size:15px;margin:0 0 6px}h3{font-size:13px;margin:14px 0 6px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
pre{white-space:pre-wrap;background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:8px;font-size:12.5px;margin:0}
.scale{display:grid;gap:4px}.scale label{display:grid;grid-template-columns:28px 1fr;gap:6px;padding:6px;border:1px solid var(--bd);border-radius:6px;cursor:pointer;font-size:13px}
.scale label:has(input:checked){border-color:var(--acc);background:var(--chg)}.scale b{font-size:15px}
.note{font-size:12px;color:var(--mut)}textarea{width:100%;min-height:50px;padding:6px;border:1px solid var(--bd);border-radius:6px;background:var(--bg)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}details{margin-top:6px}
@media (max-width:900px){.wrap{grid-template-columns:1fr}nav{position:static;max-height:none;display:flex;flex-wrap:wrap}nav button{width:auto}main{grid-template-columns:1fr}.doc{position:static;max-height:none}}
</style></head><body>
<header><h1>Ledgerline · output scoring for judge calibration</h1><span class="pill" id="rv"></span><span class="pill" id="prog"></span>
<span class="pill">LLM-judge scores are not in this page</span>
<label class="row note">Rater initials <input id="rater" size="6" style="padding:4px 6px;border:1px solid var(--bd);border-radius:5px;background:var(--bg)"></label>
<button class="primary" id="export">Export CSV</button><button id="importBtn">Resume from CSV</button><input type="file" id="importFile" accept=".csv" hidden></header>
<div class="wrap"><nav id="nav"></nav><main id="main"></main></div>
<script>
const DATA = /*__DATA__*/null, R = DATA.meta.rubric, KEY = "ll-judge-cal-" + DATA.meta.run_id + "-" + DATA.meta.rubric_version;
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) {}
S.c = S.c || {}; let cur = 0;
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const done = id => S.c[id] && S.c[id].g && S.c[id].k;
function scale(dim, key, r) {
  return `<div class="scale">${[5,4,3,2,1].map(n => `<label><input type="radio" name="${key}" value="${n}" ${r[key]==n?"checked":""} hidden><b>${n}</b><span>${esc(R[dim].anchors[n])}</span></label>`).join("")}</div>`;
}
function render() {
  const c = DATA.cases[cur], r = S.c[c.case_id] = S.c[c.case_id] || {};
  document.getElementById("prog").textContent = `${DATA.cases.filter(x => done(x.case_id)).length}/${DATA.cases.length} rated`;
  document.getElementById("nav").innerHTML = DATA.cases.map((x, i) => `<button class="${i===cur?"cur":""}" data-i="${i}">${x.case_id}<span class="${done(x.case_id)?"done":"note"}">${done(x.case_id)?"rated":"·"}</span></button>`).join("");
  document.querySelectorAll("nav button").forEach(b => b.onclick = () => { cur = +b.dataset.i; render(); });
  document.getElementById("main").innerHTML = `
  <section class="card doc" id="doc"><h2>${c.case_id} · ${esc(c.document)}</h2><img src="${c.image}" alt="Source document ${c.case_id}"></section>
  <section class="card">
    <h3>What you are scoring (the pipeline's explanation, exactly as the judge sees it)</h3><pre>${esc(c.explanation)}</pre>
    <h3>Reference data the controls used (vendor master, purchase orders, prior invoices, processing date)</h3><pre>${esc(JSON.stringify(c.reference, null, 1))}</pre>
    <details><summary class="note">Control policy: what the checks are and when "all checks passed" is true</summary><pre>${esc(DATA.meta.policy)}</pre></details>
    <p class="note">Score the explanation against the document, the reference data and the policy, not against what you think the right route is. Issues to look for: ${esc(R.issues_to_look_for.join("; "))}.</p>
    <h3>Grounding</h3><p class="note" style="margin-top:0">${esc(R.grounding.question)}</p>${scale("grounding","g",r)}
    <h3>Completeness</h3><p class="note" style="margin-top:0">${esc(R.completeness.question)}</p>${scale("completeness","k",r)}
    <h3>Notes (optional)</h3><textarea id="notes" placeholder="Which claim is unsupported, or what is missing">${esc(r.notes || "")}</textarea>
    <div class="row" style="justify-content:space-between;margin-top:10px"><button id="prev" ${cur===0?"disabled":""}>← Previous</button><span class="note" id="msg"></span><button class="primary" id="next">${cur===DATA.cases.length-1?"Done":"Save & next →"}</button></div>
  </section>`;
  document.getElementById("doc").querySelector("img").onclick = () => document.getElementById("doc").classList.toggle("zoom");
  document.querySelectorAll("input[type=radio]").forEach(i => i.onchange = () => { r[i.name] = +i.value; r.at = new Date().toISOString(); save(); render(); });
  document.getElementById("notes").oninput = e => { r.notes = e.target.value; save(); };
  document.getElementById("prev").onclick = () => { cur--; render(); };
  document.getElementById("next").onclick = () => {
    if (!document.getElementById("rater").value.trim()) { document.getElementById("msg").textContent = "Enter rater initials first."; return; }
    if (!done(c.case_id)) { document.getElementById("msg").textContent = "Pick both scores (or use the left list to skip)."; return; }
    if (cur < DATA.cases.length - 1) { cur++; render(); } };
}
document.getElementById("rv").textContent = "rubric " + DATA.meta.rubric_version;
document.getElementById("rater").value = S.rater || "";
document.getElementById("rater").oninput = e => { S.rater = e.target.value.trim(); save(); };
const cell = v => { const s = String(v ?? ""); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
document.getElementById("export").onclick = () => {
  const lines = ["case_id,human_grounding_1to5,human_completeness_1to5,notes,rater,rated_at,run_id,rubric"];
  for (const c of DATA.cases) { const r = S.c[c.case_id] || {};
    lines.push([c.case_id, r.g || "", r.k || "", r.notes || "", S.rater || "", r.at || "", DATA.meta.run_id, DATA.meta.rubric_version].map(cell).join(",")); }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], {type: "text/csv"}));
  a.download = "ledgerline_judge_calibration.csv"; a.click();
};
document.getElementById("importBtn").onclick = () => document.getElementById("importFile").click();
document.getElementById("importFile").onchange = async e => {
  const t = await e.target.files[0].text(), rows = []; let row = [], cl = "", q = false;
  for (let i = 0; i < t.length; i++) { const ch = t[i];
    if (q) { if (ch === '"' && t[i+1] === '"') { cl += '"'; i++; } else if (ch === '"') q = false; else cl += ch; }
    else if (ch === '"') q = true; else if (ch === ",") { row.push(cl); cl = ""; } else if (ch === "\n") { row.push(cl); rows.push(row); row = []; cl = ""; } else if (ch !== "\r") cl += ch; }
  const [h, ...rs] = rows, ix = k => h.indexOf(k);
  for (const x of rs) { const id = x[ix("case_id")]; if (!id) continue;
    S.c[id] = { g: +x[ix("human_grounding_1to5")] || undefined, k: +x[ix("human_completeness_1to5")] || undefined, notes: x[ix("notes")], at: x[ix("rated_at")] };
    S.rater = x[ix("rater")] || S.rater; }
  document.getElementById("rater").value = S.rater || ""; save(); render();
};
render();
</script></body></html>
"""

if __name__ == "__main__":
    main()
