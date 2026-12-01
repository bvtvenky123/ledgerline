# Runbook

All commands run from the repo root on Windows with `.\.venv\Scripts\python` (written `python` below).
Live commands need `OPENAI_API_KEY` and `LIVE_CALLS_ENABLED=true` in `.env`. They estimate an upper-bound cost
first and refuse to start if the ledger would exceed `BUDGET_CEILING_USD`, or if `--yes` is missing.

## Everyday

| Task | Command | Model calls |
|---|---|---|
| Five samples end to end | `python scripts/run_samples.py` (`--live` for real calls) | replay / live |
| Tests | `python -m pytest -q` | none (mocked) |
| Verify dataset and label hashes | `python scripts/verify_hashes.py` | none |
| Local app | `powershell -ExecutionPolicy Bypass -File scripts\run_local.ps1` | replay unless enabled |
| Check `.env` without printing values | `python scripts/check_env.py` | none |
| Regenerate the dataset | `python scripts/gen_dataset.py` (deterministic; check with `verify_hashes.py`) | none |

## Evaluation

| Step | Command |
|---|---|
| Estimate cost | `python -m evals.run estimate --set dev` |
| Five samples | `python -m evals.run run --set sample5 --live --yes --labels v1.1 --label <name>` |
| Development set (30) | `python -m evals.run run --set dev --live --yes --labels v1.1 --label <name>` |
| Compare two runs | `python -m evals.run compare <runA> <runB>` |
| Freeze development choices | `python -m evals.run freeze --run <dev_run>` (done: tag `eval-freeze-1`) |
| Held-out (20), once | `python -m evals.run run --set heldout --live --yes --confirm-heldout --labels <reviewed version> --label final-heldout` |
| Export replay for the demo | `python -m evals.run export-replay --run <dev_run>` |

Guards:
- A development or held-out run refuses labels that are not human-reviewed and frozen.
- A held-out run refuses if the app code hash or prompt hash differs from `evals/FROZEN_DEV_CHOICES.json`.

## Evidence checks (no model calls, no cost)

| Task | Command |
|---|---|
| Bank control: same mocked input under rules-v1 vs rules-v2 | `git worktree add <dir> 61fd14f` (and `eval-freeze-1`), then `python scripts/compare_bank_control.py <dir> [--oracle-dev]` |
| Langfuse trace check for a saved run (read-only; needs Langfuse keys) | `python scripts/verify_langfuse_run.py <run_id>` |

## Human review steps

1. **Label review:**
   - Build the page: `python scripts/build_label_review.py heldout v1.1`.
   - Open `evals/review/label_review_heldout.html`, review the cases and export the CSV.
   - Apply it: `python -m evals.run apply-label-review --split heldout --csv <file> --from-version v1.1 --to-version v1.2 --reviewer-profile "<who/how>"`.
   - Unresolved cases are listed and nothing is written.
2. **Judge calibration:**
   - Run the judge: `python -m evals.run judge --run <dev_run> --live --yes`.
   - Build the page: `python scripts/build_judge_calibration.py <dev_run>`. It writes
     `evals/review/judge_calibration_<dev_run>_<rubric>.html`, with the same reference data and policy the judge
     receives. Rate the outputs and export the CSV.
   - Compute agreement: `python -m evals.run agreement --run <dev_run> --human <csv>`.

## Demo operations (Render)

- **Health:** `GET /api/health` returns `{"status":"ok"}`. Configuration: `GET /api/config` shows the mode (replay)
  and the source run.
- **Reset demo state:** `POST /api/reset` with body `{"confirm": true}`. This re-seeds 8 invoices from the recorded
  run. State also resets on every restart (ephemeral disk).
- **Deploy:** pushing to `main` auto-deploys (Blueprint `render.yaml`).
  - **Roll back:** use the Render dashboard (Events → previous deploy → Rollback) or revert the commit.
- **The free plan sleeps** after about 15 minutes idle. The first request can take up to a minute.
- **Keep it replay only:** never add `OPENAI_API_KEY` or Langfuse keys to the public service.

## Incidents seen during the project

| Symptom | Cause | Fix |
|---|---|---|
| First document of a concurrent run fails with an httpx import error, or a trace is missing | Langfuse client initialised lazily from worker threads (reproduced); an httpx import race is suspected | Thread-safe init, warm-up on the main thread, a fresh context per document |
| Process exits with `0xC0000374` after a run | PDFium is not thread-safe | Process-wide lock around all PDFium use |

## After the demo

**Revoke the OpenAI and Langfuse demo keys** in their dashboards. Deleting `.env`, files or chats does not revoke
keys.
