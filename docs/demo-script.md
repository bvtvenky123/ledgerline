# Demo recording script (about 2½ minutes, ~310 spoken words)

Recorded video: [Watch the demo (2 min 22 sec)](https://www.youtube.com/watch?v=1b-kVlEpLpk) · Live demo: https://ledgerline-hc1f.onrender.com · Repository: https://github.com/bvtvenky123/ledgerline

## Preparation (three tabs)

1. **GitHub README**, at the top: https://github.com/bvtvenky123/ledgerline
2. **Live app**, already awake and reset:
   - open https://ledgerline-hc1f.onrender.com a couple of minutes early and wait for the Inbox to list
     8 invoices;
   - click **Reset demo**.
3. **Controlled V1/V2 comparison**, opened at its table:
   [docs/failure-buckets.md, section 4](https://github.com/bvtvenky123/ledgerline/blob/main/docs/failure-buckets.md#4-the-control-change-success-definition-and-evidence)

During the recording: no uploads, no approvals, no live model calls, and no Langfuse dashboard.

## Script

| Time | Screen and action | Words to say |
|---|---|---|
| 0:00–0:25 | **Tab 1, README top.** Point at the line under the headline. | "This is Ledgerline. It extracts invoice fields, checks amounts, purchase orders and bank details, and routes each invoice for automatic posting, human review or a hold. The problem: clerks key invoices by hand, and an undetected duplicate or an unverified bank change can lead to an incorrect payment." |
| 0:25–0:45 | **Tab 1.** Point at the headline, then scroll to the **Demo** box. | "On a synthetic held-out set it routed 19 of 20 invoices correctly and auto-posted 12, with no wrong auto-posts observed. The data is synthetic and small, and the labels were reviewed by one non-specialist with ChatGPT help. The public demo replays recorded model outputs, and posting is simulated." |
| 0:45–1:10 | **Tab 2, live app.** Click **H02** in the Inbox. Point at the extracted fields, the boxes on the document, the **Evidence** list and the **SIMULATED ERP entry**. | "Here's invoice H02. One model call extracted these fields. The required fields, such as vendor, invoice number, date, currency and total, were each found in the PDF's own text; those are the boxes. The arithmetic, purchase-order and bank checks passed, so it went to the simulated ERP automatically." |
| 1:10–1:30 | **Tab 2.** Click **X02**. Point at the bank-hold message and the unavailable **Approve & post (SIMULATED)** button. | "X02 is different. Its bank account doesn't match the vendor master, so it's on hold, and approval is unavailable; a bank change needs out-of-band verification. Its 'new bank details' notice was also flagged as an injection attempt. That's ordinary business wording, a known false flag." |
| 1:30–2:05 | **Tab 1.** Click **Failure buckets** in the jump links. Then switch to **Tab 3** (the comparison table). | "I grouped the failures into buckets. The visible one was scanned SWIFT codes being misread, causing false holds, and a prompt change didn't fix it. A mocked test found something worse: if the model left the bank details out, the old rules let the invoice auto-post. So the one targeted change checks the PDF text independently. Across eight designed scenarios, unsafe auto-posts dropped from three to zero. That's a control improvement, not better extraction." |
| 2:05–2:30 | **Tab 1.** Scroll up to **Held-out result (frozen, run once)**. | "The frozen held-out run auto-posted 60 percent, below the 70 percent target, and its one miss was the same scanned-code misread. Every held-out document was traced in Langfuse, and the trace checks are saved in the repository. Next step: OCR or a second read for scanned bank codes, then fresh held-out testing." |

Every statement above is backed by a saved artifact; see the
[traceability index](evaluation-results.md#traceability-index).
