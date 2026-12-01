# Demo recording script (target 3:45, maximum 5:00)

Live demo: https://ledgerline-hc1f.onrender.com · Repository: https://github.com/bvtvenky123/ledgerline

## Preparation checklist

- [ ] **Two minutes before recording,** open https://ledgerline-hc1f.onrender.com. The free plan sleeps when idle.
      Wait until the Inbox lists 8 invoices.
- [ ] Click **Reset demo** in the Inbox, so every invoice is in its seeded state: H02, D03 and A07 posted; the
      others not acted on.
- [ ] Open these browser tabs in order:
  1. the GitHub README, top of page;
  2. the live app (Inbox);
  3. [docs/failure-buckets.md](failure-buckets.md), scrolled to section 1;
  4. the same file, scrolled to section 4 (the rules-v1 vs rules-v2 table);
  5. the README, scrolled to "Results and experiment story".
- [ ] Use a window wide enough that the document preview and the fields are side by side.
- [ ] Do not claim production readiness, measured time savings, or anything not on these pages.

## Script

| Time | Screen and action | What to say |
|---|---|---|
| 0:00–0:20 | **Tab 1, README headline.** | "Ledgerline is an invoice-review pipeline I built for a simulated accounts-payable engagement. On a synthetic held-out set it routed 19 of 20 invoices correctly and auto-posted 12, with no wrong auto-posts observed. That's a small synthetic dataset, reviewed by one non-specialist with ChatGPT help, so these are demo results, not production accuracy." |
| 0:20–0:40 | **Tab 2, live app.** Point at the **Synthetic data** and **ERP posting SIMULATED** badges. | "What you'll see is the public demo. It replays model outputs recorded from a real run; there are no live model calls, the documents are synthetic, and posting to the ERP is simulated. No payments happen." |
| 0:40–1:00 | **Tab 3, failure-buckets section 1.** | "The problem: clerks key invoices by hand, and an undetected duplicate or an unverified bank change can lead to an incorrect payment. The pilot targets were 70% straight-through, under 1% field error, traceable evidence, 95% of duplicates caught, and under a minute per exception. I'll come back to which of these I met." |
| 1:00–1:30 | **Tab 2.** Click **H02** in the Inbox. Point at the boxes on the document, the **Evidence** list marked verified, and the **SIMULATED ERP entry**. | "Here's a clean invoice. One model call extracts the fields. Then code takes over: every required value has to be found in the PDF's own text, which is these boxes. Arithmetic, vendor, PO, duplicates and bank details are all checked in code. Everything passed, so it was posted automatically, to a simulated ERP, and posting is idempotent." |
| 1:30–2:00 | Click **X02**. Point at the **bank hold** message and the disabled **Approve & post (SIMULATED)**. Then click **E03**, type a note, click **Approve & post (SIMULATED)**, and show the refusal and the **Audit trail**. | "X02's bank account differs from the vendor master, so it's held, and no reviewer can release that here. By the way, the model also flagged its 'new bank details' notice as an injection attempt. That's ordinary business wording, a false flag our review only caught later; X01 is the real injection example. E03's line items don't add up, and even with a note, approval is refused until the data is corrected. Every action lands in the audit trail." |
| 2:00–2:35 | **Tab 3, scroll to section 2 (buckets), then tab 4 (section 4 table).** | "On the 30 development invoices, the failures grouped into buckets. The visible one was scanned SWIFT codes misread, causing false bank holds, which is safe but extra work. Testing with mocked model output found a worse one: if the model simply left the bank details out, the old rules auto-posted a changed bank account. Same invoice, same omission: version one posts it, version two blocks it, because it now reads the PDF text independently. That is controlled evidence about the rules, not better extraction." |
| 2:35–3:10 | **Tab 5, results table.** Point at rows 2, 4 and 5. | "I also tried one prompt change for the SWIFT problem: it fixed one case and broke another, so I kept the original prompt. Development routing went from 28 to 29 out of 30, but the new rule never fired, so that's model variation, not my change. Then I froze everything and ran the held-out set once: 19 of 20, 12 auto-posted, none posted wrongly. I also checked an LLM judge against assisted human ratings. It agreed on most outputs, but four of five disagreements were judge errors, such as inventing arithmetic problems, so it still needs a human check." |
| 3:10–3:40 | Stay on tab 5, then scroll to **Known failures and limitations**. | "Straight-through was 60% on held-out and 50% in development, below the 70% target. All three seeded duplicates were detected across development and held-out sets, but that is too few to establish reliable 95% recall. Human handling time was not measured. The biggest remaining problem: the one held-out miss was the same scanned SWIFT misread as in development. The next step is OCR or a second independent read of bank codes on images, plus closing a gap where an unknown vendor skips the PO-ownership check, then re-testing on fresh held-out data. Everything I've shown links to saved runs in the repository." |

**Fallback if the app is slow to wake:** narrate the 1:00–2:00 segments from the
[five-sample outputs](../examples/sample5/replay/SUMMARY.md). Say that you are showing recorded output files.
