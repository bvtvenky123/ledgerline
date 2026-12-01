# Executive summary (simulated engagement)

**Problem.** Cargoway's 12 AP clerks key about 20,000 invoices a month by hand. Errors cause duplicate or
misdirected payments.

**What was built.** A bounded pipeline:
- one AI extraction call per invoice;
- code-enforced controls (arithmetic, vendor, PO, duplicates, bank details);
- evidence for every posted field;
- a human review screen, and simulated, idempotent ERP posting.

**Results so far (synthetic; observed, not established).**
- 99.4% field accuracy (F1); 0 invoices posted wrongly; 15 of 30 posted without human touch; about $0.49 of
  model cost per 1,000 invoices.
- On 20 held-out invoices, tested once on a frozen version: 19 routed correctly, 0 posted wrongly, 12 posted
  without human touch. The one miss was a scanned duplicate sent to a bank hold because its bank code was
  misread. Nothing was paid.

**What is not proven.**
- Real-invoice accuracy, the 70% straight-through target, duplicate detection at scale (only three seeded
  duplicates), and clerk time saved (not measured).
- Scanned invoices still produce misread bank codes, which go to a person.

**Judge lesson.** An AI grader checked against ChatGPT-assisted human ratings made errors on 4 of 30
outputs (for example, invented arithmetic problems), so automated grading still needs a person.

**Recommendation.** A 4-week shadow pilot on real invoices, with Internal Audit defining the evidence standard
before any straight-through posting.
