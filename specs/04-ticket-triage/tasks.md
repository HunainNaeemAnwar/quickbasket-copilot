# Tasks: Ticket triage (Bonus)

- Feature: 04 Ticket triage
- Plan: `specs/04-ticket-triage/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`R19`–`R23`): Write offline unit tests for `TicketTriage`, `apply_priority_rules`, and `triage_message`**
  - Files: `tests/test_triage.py`
  - Done when: >= 6 tests covering `R19`–`R23` run and fail (`copilot/triage.py` not implemented yet).

- [x] **Task 2 (`R19`–`R23`): Implement `copilot/triage.py`**
  - Files: `copilot/triage.py`
  - Implement `TicketTriage`, `apply_priority_rules`, and `triage_message` using `model.with_structured_output(TicketTriage)` and `mask_pii`.
  - Done when: Task 1 tests in `tests/test_triage.py` pass via `uv run pytest`.

- [x] **Task 3 (`R19`): Add `triage` CLI subcommand and test**
  - Files: `copilot/cli.py`, `tests/test_triage.py`
  - Add `triage "message"` subcommand to `copilot/cli.py` and a CLI smoke test in `tests/test_triage.py`.
  - Done when: `uv run pytest` passes with all triage and existing tests green.

- [x] **Task 4 (`G11`): Add triage evaluation to `evals/run_evals.py` and update `evals/results.md`**
  - Files: `evals/run_evals.py`, `evals/results.md`, `specs/04-ticket-triage/spec.md`
  - Run `uv run pytest -v`, then run `uv run python -m evals.run_evals` once and verify `G11` tool >= 9/12, `G11` triage >= 9/12, and `G12` == 10/10.
  - Set `specs/04-ticket-triage/spec.md` Status to `Done` and tick all tasks.
