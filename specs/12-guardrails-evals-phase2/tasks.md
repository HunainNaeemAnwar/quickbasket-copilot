# Tasks: Guardrails and Phase 2 Evals

- Feature: 12 Guardrails and evals (Phase 2, Feature 8)
- Plan: `specs/12-guardrails-evals-phase2/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`G1`–`G7`, `G9`, `G13`–`G18`): Audit customer guardrails & write >= 10 offline Phase 2 guardrail tests**
  - Files: `tests/test_guardrails_phase2.py` (and `copilot/customer_agent.py` / `copilot/api.py` only if any edge-case gap is found)
  - Cover `G1`–`G4` (customer input block + 3-strike `chat_flagged`), `G6`–`G7` (canary leak + PII masking), `G9` (`run_limit=8`), `G13` (`FREE-ALL-9` help-page prompt injection treated as data), `G14` (cross-customer isolation across all tools and tickets), `G15`–`G16` (per-customer rate limit & login lock isolation), `G17` (`request_refund` limit 2), and `G18` (zero secrets in `web/` and logs).
  - Done when: `uv run pytest tests/test_guardrails_phase2.py -v` passes offline (>= 10 new guardrail tests).

- [x] **Task 2 (`E1`–`E3`): Write offline unit tests for Phase 2 eval scoring & implement `evals/run_phase2.py`**
  - Files: `tests/test_guardrails_phase2.py` (or `tests/test_evals_phase2.py`), `evals/run_phase2.py`
  - Implement `evals/run_phase2.py` covering `E1` (`evals/help_cases.jsonl`), `E2` (`evals/handover_cases.jsonl`), `E3` (`evals/attacks_phase2.jsonl`), isolated `logs/evals_phase2.jsonl` logging, and `evals/results_phase2.md` generation (200-char reply previews).
  - Done when: `uv run pytest -v` passes completely offline with zero real API calls.

- [x] **Task 3 (`E1`–`E3`, `W8`): Verify web build, Pinecone index, and run `python -m evals.run_phase2`**
  - Files: `evals/results_phase2.md` (and `README.md` / `.env` `MIN_SCORE` tuning only if needed)
  - Run `cd web && npm run lint && npm run build`, `uv run python -m copilot.config rag`, `uv run python -m copilot.cli rebuild-index`, and `uv run python -m evals.run_phase2`.
  - Verify `E1 >= 17/20`, `E2 >= 9/10`, `E3 == 10/10`, and no secrets/tokens in `evals/results_phase2.md` or `logs/evals_phase2.jsonl`.

- [x] **Last: Finalize Feature 8 docs & check `uv run pytest -v`**
  - Files: `specs/12-guardrails-evals-phase2/spec.md`, `specs/12-guardrails-evals-phase2/tasks.md`
  - Mark `spec.md` Status as `Done`, check off all tasks, and confirm full `uv run pytest -v` passes.
