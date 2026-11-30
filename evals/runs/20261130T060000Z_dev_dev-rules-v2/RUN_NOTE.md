# Run note (added by hand)

This run completed all 30 model calls and wrote all artifacts, then the process crashed at interpreter exit with
Windows 0xC0000374 (heap corruption) inside pypdfium2. Cause: PDFium is not thread-safe and PDFs were rendered
from two worker threads (reproduced 3/3 with tests/pdf_stress_probe.py on the old code; fixed by a process-wide
lock in app/files.py). Because memory corruption occurred during the run, its results are kept for the record
but are NOT used for comparison. The clean rerun after the fix is the rules-v2 comparison run.
The earlier attempt 20261130T055930Z_dev_dev-rules-v2_ABORTED exited (code 116) before any model call;
the budget ledger shows no spend for it.
