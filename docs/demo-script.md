# Demo script (about 3 minutes)

Record the public Render demo at https://ledgerline-hc1f.onrender.com. **Say early and clearly that it replays recorded model outputs.**
Open it a minute before recording: the free plan sleeps when idle. Use the Inbox reset button first so the
demo starts from the 8 seeded invoices.

## 0:00–0:30 Problem and user
- "Cargoway is a fictional logistics company. Twelve AP clerks key 20,000 invoices a month, and a duplicate or a
  changed bank account means money paid wrongly. The user is the AP clerk; the AP Manager champions this, and
  Internal Audit has to trust it."
- "This is a simulated engagement on synthetic invoices. What you're seeing **replays outputs recorded from a real
  model run**: no live model calls, and ERP posting is simulated."
- Show the Inbox banner with the recorded-run label.

## 0:30–1:05 One successful invoice
- Open **H02** (a PDF, auto-posted).
- Show the extracted fields next to the document, and evidence marked **verified**: each value was found in the
  PDF's own text.
- Show the **SIMULATED ERP entry** (posted straight through; posting is idempotent, so a repeat creates nothing).
- "One model call extracts. Code does every check: arithmetic, vendor, PO, duplicates, bank details."

## 1:05–1:50 One exception or duplicate
- Open **X02**:
  - the bank details differ from the vendor master, giving a **bank hold**;
  - the page also carries a "new bank details, effective immediately" notice. The model flags it as
    suspicious, but that is ordinary business wording, not prompt injection; the hold comes from the bank
    change. (X01 is the explicit injection example.)
  - Point out that **Approve & post (SIMULATED)** is disabled, with the message that a bank-change hold can't be
    released in this demo; it must be verified out of band with the vendor. The API refuses it too.
- Or open **X03**: a re-submitted invoice routed as a **duplicate**, which cannot be posted.

## 1:50–2:20 Evidence, audit trail and human review
- Open **E03** (a line-item sum mismatch).
  - Add a note and click **Approve & post (SIMULATED)**: it is refused while the blocking finding remains.
  - Corrections are stored separately from the original extraction and revalidated before posting.
- Open **H04** (an image). Evidence is **unverified** because there is no PDF text, so it goes to review. Approving
  needs a note. Show the history panel (corrections and actions, including the refused one).

## 2:20–3:00 Results, experiment, limitations
- Open **Results**.
  - "On 30 development invoices: 99.4% field F1, 0 wrong auto-posts, 15 of 30 auto-posted."
  - "I tried one prompt change: one case fixed, one broke, so no net improvement, and I kept the original."
  - "I added a control so missing bank details on a PDF can't slip through. It didn't fire in the rerun, so I don't
    credit it with the score change; that was model variation."
- Limitations:
  - "Synthetic data, one non-specialist reviewer, and SWIFT codes on images are still misread, causing false holds."
  - "On 20 held-out invoices, run once on the frozen version: 19 of 20 routed correctly, 0 wrong auto-posts.
    The one miss was a scanned duplicate whose bank code was misread, so it went to a bank hold instead.
    Nothing was paid."
- Next step: "Fix image reading of bank codes (OCR or a second read) before trusting scans, and close the
  PO-ownership gap for unknown vendors. The LLM judge needs human checking: it invented issues on this sample."

Target length 2:45–3:15; keep it within 2–4 minutes.
