"""Build a self-contained, local, BLIND label-review page for one split (development or held-out).

Inputs: generated labels (evals/golden/labels_v1.jsonl), the case documents and their reference data.
It never reads evals/runs, so no model prediction can appear in the page.
Output: evals/review/label_review_<split>.html (gitignored; open it in a browser, no server needed).
The page exports a CSV that `python -m evals.run apply-label-review --csv <file>` turns into versioned labels.

Usage: python scripts/build_label_review.py                       # dev, from labels_v1
       python scripts/build_label_review.py heldout v1.1          # held-out, from labels_v1.1
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pypdfium2 as pdfium  # noqa: E402
from PIL import Image  # noqa: E402

from app.schemas import FIELD_NAMES, REQUIRED_FIELDS  # noqa: E402

GOLD = ROOT / "evals" / "golden"
SEEN_IN_CHAT = {"H02", "H04", "X01", "X02", "E03"}  # sample-5 results were discussed before this review


def page_jpeg(doc: Path) -> str:
    if doc.suffix.lower() == ".pdf":
        pdf = pdfium.PdfDocument(doc.read_bytes())
        img = pdf[0].render(scale=2.2).to_pil()
    else:
        img = Image.open(doc)
        img.load()
    img = img.convert("RGB")
    if img.width > 1500:
        img = img.resize((1500, round(img.height * 1500 / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def context_for(label: dict, fixtures: dict) -> dict:
    vid = label["expected"].get("vendor_id")
    return dict(
        as_of=fixtures.get("as_of"),
        vendor_master=[v for v in fixtures.get("vendors", []) if v.get("vendor_id") == vid],
        purchase_orders=[p for p in fixtures.get("purchase_orders", []) if p.get("vendor_id") == vid],
        prior_invoices=[p for p in fixtures.get("prior_invoices", []) if p.get("vendor_id") == vid],
        note=fixtures.get("note"),
    )


def main():
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    version = sys.argv[2] if len(sys.argv) > 2 else "v1"
    if split not in ("dev", "heldout"):
        sys.exit("split must be dev or heldout")
    out_path = ROOT / "evals" / "review" / f"label_review_{split}.html"
    labels_path = GOLD / f"labels_{version}.jsonl"
    labels = {l["case_id"]: l for l in map(json.loads, labels_path.read_text(encoding="utf-8").splitlines())}
    ids = json.loads((GOLD / "splits.json").read_text(encoding="utf-8"))[split]
    cases = []
    for cid in ids:
        lab = labels[cid]
        d = ROOT / "data" / "cases" / cid
        doc = next(p for p in d.iterdir() if p.name.startswith("document"))
        fx = json.loads((d / "fixtures.json").read_text(encoding="utf-8"))
        exp = lab["expected"]
        cases.append(dict(
            case_id=cid, slice=lab["slice"], check_type=lab.get("check_type"), format=lab.get("format"),
            document=doc.relative_to(ROOT).as_posix(), image=page_jpeg(doc),
            fields={f: exp.get(f) for f in FIELD_NAMES}, line_items=exp.get("line_items") or [],
            vendor_id=exp.get("vendor_id"), expected_route=lab["expected_route"],
            expected_flags=lab.get("expected_flags") or [], expected_duplicate=lab.get("expected_duplicate"),
            rationale=lab.get("rationale"), context=context_for(lab, fx), seen_in_chat=cid in SEEN_IN_CHAT))
    meta = dict(split=split, split_title=("held-out set" if split == "heldout" else "development set"),
                labels_file=labels_path.name,
                labels_sha256=hashlib.sha256(labels_path.read_bytes()).hexdigest(),
                required=sorted(REQUIRED_FIELDS), fields=list(FIELD_NAMES),
                routes=["auto_post", "review", "hold_bank", "duplicate", "error"])
    html = TEMPLATE.replace("/*__DATA__*/null", json.dumps(dict(meta=meta, cases=cases)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size / 1e6:.1f} MB, {len(cases)} {split} cases from "
          f"{labels_path.name}). "
          f"Predictions are not included (evals/runs is never read).")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Label Review</title>
<style>
:root{--bg:#f7f7f8;--card:#fff;--fg:#18181b;--mut:#6b7280;--bd:#e4e4e7;--acc:#2563eb;--ok:#15803d;--warn:#b45309;--bad:#b91c1c;--chg:#fef3c7}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#111214;--card:#1b1c1f;--fg:#ececee;--mut:#9ca3af;--bd:#2e2f33;--acc:#60a5fa;--ok:#4ade80;--warn:#fbbf24;--bad:#f87171;--chg:#3b3215}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,-apple-system,Segoe UI,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--card);border-bottom:1px solid var(--bd);padding:10px 16px;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
header h1{font-size:16px;margin:0 8px 0 0}.pill{font-size:12px;padding:2px 8px;border-radius:99px;border:1px solid var(--bd);color:var(--mut)}
button,select,input,textarea{font:inherit;color:inherit}button{border:1px solid var(--bd);background:var(--card);border-radius:6px;padding:6px 10px;cursor:pointer}
button.primary{background:var(--acc);color:#fff;border-color:var(--acc)}button:disabled{opacity:.5;cursor:default}
.wrap{display:grid;grid-template-columns:200px minmax(0,1fr);gap:0;min-height:calc(100vh - 56px)}
nav{border-right:1px solid var(--bd);background:var(--card);padding:8px;overflow:auto;max-height:calc(100vh - 56px);position:sticky;top:56px}
nav button{display:flex;width:100%;justify-content:space-between;margin:2px 0;padding:5px 8px;font-size:13px;border:none;background:none;text-align:left}
nav button.cur{background:var(--bg);outline:1px solid var(--bd)}
.st{font-size:11px;padding:1px 6px;border-radius:99px}.st-accepted{color:var(--ok);border:1px solid var(--ok)}.st-corrected{color:var(--warn);border:1px solid var(--warn)}.st-unsure{color:var(--bad);border:1px solid var(--bad)}.st-pending{color:var(--mut);border:1px solid var(--bd)}
main{padding:16px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:start}
.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px}
.doc img{width:100%;height:auto;border:1px solid var(--bd);border-radius:6px;background:#fff;cursor:zoom-in}
.doc.zoom img{width:200%;max-width:none;cursor:zoom-out}.doc{overflow:auto;max-height:calc(100vh - 90px);position:sticky;top:72px}
h2{font-size:15px;margin:0 0 6px}h3{font-size:13px;margin:14px 0 6px;color:var(--mut);text-transform:uppercase;letter-spacing:.04em}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid var(--bd);padding:5px 6px;text-align:left;vertical-align:middle}th{color:var(--mut);font-weight:500}
td input{width:100%;padding:4px 6px;border:1px solid var(--bd);border-radius:5px;background:var(--bg)}tr.changed td{background:var(--chg)}
.req{color:var(--bad)}.mut{color:var(--mut)}.note{font-size:12px;color:var(--mut)}textarea{width:100%;min-height:60px;padding:6px;border:1px solid var(--bd);border-radius:6px;background:var(--bg)}
.warn{border-left:3px solid var(--warn);padding:6px 10px;background:var(--chg);border-radius:4px;font-size:13px;margin:8px 0}
.row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.ctx{font-size:12px;white-space:pre-wrap;background:var(--bg);border:1px solid var(--bd);border-radius:6px;padding:8px;max-height:220px;overflow:auto}
.decide button{flex:1;min-width:150px}
@media (max-width:900px){.wrap{grid-template-columns:1fr}nav{position:static;max-height:none;display:flex;flex-wrap:wrap}nav button{width:auto}main{grid-template-columns:1fr}.doc{position:static;max-height:none}}
</style></head><body>
<header>
  <h1 id="title">Ledgerline · blind label review</h1>
  <span class="pill" id="prog"></span>
  <span class="pill">Model predictions are not in this page</span>
  <label class="row note">Reviewer initials <input id="reviewer" size="6" style="padding:4px 6px;border:1px solid var(--bd);border-radius:5px;background:var(--bg)"></label>
  <button class="primary" id="export">Export CSV</button>
  <button id="importBtn">Resume from CSV</button><input type="file" id="importFile" accept=".csv" hidden>
</header>
<div class="wrap"><nav id="nav"></nav><main id="main"></main></div>
<script>
const DATA = /*__DATA__*/null;
const KEY = "ll-label-review-" + DATA.meta.split + "-" + DATA.meta.labels_sha256.slice(0, 12);
document.getElementById("title").textContent = `Ledgerline · blind label review (${DATA.meta.split_title}, ${DATA.cases.length} cases)`;
let S = {}; try { S = JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { S = {}; }
let cur = 0;
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} };
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const st = id => (S.cases?.[id]?.decision) || "pending";
const ensure = c => { S.cases = S.cases || {}; return S.cases[c.case_id] = S.cases[c.case_id] || { fields: {}, route: c.expected_route, flags: c.expected_flags.join(", "), line_items_ok: true, notes: "" }; };

function renderNav() {
  const n = DATA.cases.length, done = DATA.cases.filter(c => ["accepted","corrected"].includes(st(c.case_id))).length;
  document.getElementById("prog").textContent = `${done}/${n} reviewed`;
  document.getElementById("nav").innerHTML = DATA.cases.map((c, i) =>
    `<button class="${i===cur?"cur":""}" data-i="${i}">${c.case_id} <span class="st st-${st(c.case_id)}">${st(c.case_id)}</span></button>`).join("");
  document.querySelectorAll("nav button").forEach(b => b.onclick = () => { cur = +b.dataset.i; render(); });
}

function render() {
  const c = DATA.cases[cur], r = ensure(c);
  const rows = DATA.meta.fields.map(f => {
    const v = r.fields[f] !== undefined ? r.fields[f] : (c.fields[f] ?? "");
    const changed = r.fields[f] !== undefined && (r.fields[f] || null) !== (c.fields[f] ?? null);
    return `<tr class="${changed?"changed":""}"><td>${f}${DATA.meta.required.includes(f)?' <span class="req">*</span>':""}</td>
      <td class="mut">${c.fields[f] == null ? "<i>null</i>" : esc(c.fields[f])}</td>
      <td><input data-f="${f}" value="${esc(v)}" placeholder="empty = null (not on document)"></td></tr>`;
  }).join("");
  const li = c.line_items.length ? `<table><tr><th>Description</th><th>Qty</th><th>Unit</th><th>Amount</th></tr>${c.line_items.map(l =>
      `<tr><td>${esc(l.description)}</td><td>${esc(l.quantity)}</td><td>${esc(l.unit_price)}</td><td>${esc(l.amount)}</td></tr>`).join("")}</table>` : '<p class="note">No line items in the proposed label.</p>';
  const ctx = c.context;
  document.getElementById("main").innerHTML = `
  <section class="card doc" id="doc"><div class="row" style="justify-content:space-between;margin-bottom:6px"><h2>${c.case_id} · ${esc(c.document)}</h2><span class="note">click image to zoom</span></div>
    <img src="${c.image}" alt="Source document ${c.case_id}"></section>
  <section class="card">
    <div class="row"><span class="pill">${esc(c.slice)}</span><span class="pill">${esc(c.check_type)}</span><span class="pill">${esc(c.format)}</span><span class="st st-${st(c.case_id)}">${st(c.case_id)}</span></div>
    ${c.seen_in_chat ? '<div class="warn">You already saw model results for this case in chat (sample-5 run). Judge only against the document.</div>' : ""}
    <h3>Rationale (generator)</h3><p style="margin:0">${esc(c.rationale)}</p>
    <h3>Fields</h3><p class="note" style="margin-top:0">Check each value against the document. Change the right-hand box only if it is wrong. Dates as YYYY-MM-DD, amounts as plain decimals (1234.56), empty = not present.</p>
    <table><tr><th>Field</th><th>Proposed</th><th>Your value</th></tr>${rows}</table>
    <h3>Line items</h3>${li}
    <label class="row note" style="margin-top:6px"><input type="checkbox" id="liok" ${r.line_items_ok?"checked":""}> Line items above are correct (if not, untick and describe the fix in Notes)</label>
    <h3>Expected outcome</h3>
    <div class="row"><label>Route <select id="route">${DATA.meta.routes.map(x => `<option ${x===r.route?"selected":""}>${x}</option>`).join("")}</select></label>
      <span class="note">proposed: <b>${c.expected_route}</b></span></div>
    <div class="row" style="margin-top:6px"><label style="flex:1">Expected flags <input id="flags" value="${esc(r.flags)}" style="width:100%;padding:4px 6px;border:1px solid var(--bd);border-radius:5px;background:var(--bg)"></label></div>
    <p class="note">proposed flags: ${c.expected_flags.length ? esc(c.expected_flags.join(", ")) : "none"} · expected duplicate: ${esc(c.expected_duplicate ?? "none")} · vendor id: ${esc(c.vendor_id ?? "none (unknown vendor)")}</p>
    <h3>Reference data the controls use</h3>
    <div class="ctx">${esc(JSON.stringify({as_of: ctx.as_of, vendor_master: ctx.vendor_master, purchase_orders: ctx.purchase_orders, prior_invoices: ctx.prior_invoices, note: ctx.note}, null, 1))}</div>
    <h3>Notes</h3><textarea id="notes" placeholder="Why you changed something, or what you are unsure about">${esc(r.notes)}</textarea>
    <div class="row decide" style="margin-top:10px">
      <button class="primary" id="accept">Accept as proposed</button>
      <button id="correct">Save my corrections</button>
      <button id="unsure">Unsure (leave unreviewed)</button></div>
    <p class="note" id="msg"></p>
    <div class="row" style="justify-content:space-between;margin-top:8px"><button id="prev" ${cur===0?"disabled":""}>← Previous</button><button id="next" ${cur===DATA.cases.length-1?"disabled":""}>Next →</button></div>
  </section>`;
  document.getElementById("doc").querySelector("img").onclick = () => document.getElementById("doc").classList.toggle("zoom");
  document.querySelectorAll("td input[data-f]").forEach(inp => inp.oninput = () => { r.fields[inp.dataset.f] = inp.value.trim(); save(); inp.closest("tr").classList.toggle("changed", (inp.value.trim()||null) !== (c.fields[inp.dataset.f] ?? null)); });
  document.getElementById("route").onchange = e => { r.route = e.target.value; save(); };
  document.getElementById("flags").oninput = e => { r.flags = e.target.value; save(); };
  document.getElementById("liok").onchange = e => { r.line_items_ok = e.target.checked; save(); };
  document.getElementById("notes").oninput = e => { r.notes = e.target.value; save(); };
  const diff = () => {
    const f = Object.fromEntries(Object.entries(r.fields).filter(([k, v]) => (v || null) !== (c.fields[k] ?? null)).map(([k, v]) => [k, v || null]));
    const flags = r.flags.split(",").map(s => s.trim()).filter(Boolean);
    const flagsChanged = flags.slice().sort().join("|") !== c.expected_flags.slice().sort().join("|");
    return { f, flags, flagsChanged, any: Object.keys(f).length || r.route !== c.expected_route || flagsChanged || !r.line_items_ok };
  };
  const decide = d => {
    const reviewer = document.getElementById("reviewer").value.trim();
    const m = document.getElementById("msg");
    if (d !== "unsure" && !reviewer) { m.textContent = "Enter your reviewer initials at the top first."; return; }
    const x = diff();
    if (d === "accepted" && x.any) { m.textContent = "You changed something. Use 'Save my corrections', or undo the changes."; return; }
    if (d === "corrected" && !x.any) { m.textContent = "Nothing differs from the proposal. Use 'Accept as proposed'."; return; }
    if (d === "corrected" && !r.notes.trim()) { m.textContent = "Add a short note explaining the correction."; return; }
    r.decision = d; r.reviewer = reviewer; r.reviewed_at = new Date().toISOString(); S.reviewer = reviewer; save();
    if (cur < DATA.cases.length - 1 && d !== "unsure") cur++; render();
  };
  document.getElementById("accept").onclick = () => decide("accepted");
  document.getElementById("correct").onclick = () => decide("corrected");
  document.getElementById("unsure").onclick = () => decide("unsure");
  document.getElementById("prev").onclick = () => { cur--; render(); };
  document.getElementById("next").onclick = () => { cur++; render(); };
  renderNav();
}

const csvCell = v => { const s = String(v ?? ""); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
document.getElementById("export").onclick = () => {
  const head = ["case_id","decision","reviewer","reviewed_at","field_corrections_json","line_items_ok","expected_route","expected_flags","notes","labels_sha256"];
  const lines = [head.join(",")];
  for (const c of DATA.cases) {
    const r = S.cases?.[c.case_id] || {};
    const f = Object.fromEntries(Object.entries(r.fields || {}).filter(([k, v]) => (v || null) !== (c.fields[k] ?? null)).map(([k, v]) => [k, v || null]));
    lines.push([c.case_id, r.decision || "pending", r.reviewer || "", r.reviewed_at || "", Object.keys(f).length ? JSON.stringify(f) : "",
      r.line_items_ok === false ? "no" : "yes", r.route || c.expected_route, r.flags ?? c.expected_flags.join(", "), r.notes || "", DATA.meta.labels_sha256].map(csvCell).join(","));
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.join("\n") + "\n"], { type: "text/csv" }));
  a.download = `ledgerline_label_review_${DATA.meta.split}.csv`; a.click();
};

function parseCSV(t) {
  const rows = []; let row = [], cell = "", q = false;
  for (let i = 0; i < t.length; i++) { const ch = t[i];
    if (q) { if (ch === '"' && t[i+1] === '"') { cell += '"'; i++; } else if (ch === '"') q = false; else cell += ch; }
    else if (ch === '"') q = true; else if (ch === ",") { row.push(cell); cell = ""; }
    else if (ch === "\n") { row.push(cell); rows.push(row); row = []; cell = ""; } else if (ch !== "\r") cell += ch; }
  if (cell || row.length) { row.push(cell); rows.push(row); } return rows;
}
document.getElementById("importBtn").onclick = () => document.getElementById("importFile").click();
document.getElementById("importFile").onchange = async e => {
  const [h, ...rs] = parseCSV(await e.target.files[0].text()); const ix = k => h.indexOf(k);
  S.cases = S.cases || {};
  for (const x of rs) { const c = DATA.cases.find(c => c.case_id === x[ix("case_id")]); if (!c) continue;
    const r = ensure(c); const fc = x[ix("field_corrections_json")]; r.fields = fc ? JSON.parse(fc) : {};
    r.route = x[ix("expected_route")]; r.flags = x[ix("expected_flags")]; r.notes = x[ix("notes")]; r.line_items_ok = x[ix("line_items_ok")] !== "no";
    const d = x[ix("decision")]; if (d && d !== "pending") { r.decision = d; r.reviewer = x[ix("reviewer")]; r.reviewed_at = x[ix("reviewed_at")]; } }
  save(); render();
};
document.getElementById("reviewer").value = S.reviewer || "";
render();
</script></body></html>
"""

if __name__ == "__main__":
    main()
