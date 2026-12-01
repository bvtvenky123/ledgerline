# Case study: Ledgerline (one page)

**Context.** A simulated forward-deployed engagement for a fictional logistics company's accounts-payable team,
on synthetic data.

**Approach.**
- Scoped to one bounded pipeline instead of an agent: one extraction call, then deterministic controls.
- Built an evaluation harness before tuning.
- Had generated labels reviewed blind by a human before trusting any score.

**What happened.**
- Baseline on 30 development invoices: 99.4% field F1, 0 wrong auto-posts, 2 false bank holds caused by SWIFT
  misreads on images.
- A targeted prompt change fixed one case and broke another. That is no net improvement, so it was not adopted.
- A mocked test exposed a real control gap: a changed bank account auto-posted if the model omitted the bank
  fields. A versioned rule now checks PDF text independently.
  - It did not fire in the rerun, so the small score change was attributed to model variation, not to the fix.
- Two concurrency bugs (a telemetry race and PDFium thread-safety) were found from run artifacts, reproduced and
  fixed with regression tests.
- Held-out, run once on a tagged freeze: 19/20 routed correctly, 0 wrong auto-posts. The one miss
  was the same image SWIFT misread, on a duplicate invoice.

**Lessons.**
- Single reruns of a non-deterministic model can look like improvements.
- Controls should not depend on the model reporting a risk.
- Honest "no improvement" results are worth keeping.

- Judge calibration: the LLM judge was compared with AI-assisted human ratings. It agreed on most outputs, but
  4 of 5 disagreements were judge errors, so it still needs human checking. Calibration also exposed a control
  gap: no PO-ownership check when the vendor is unknown.

**Next.** Better image reading of bank codes; the PO-ownership gap; a shadow
pilot on real invoices.
