# Tasks: Client change card (Bonus)

- Feature: 06 Client change card
- Plan: `specs/06-client-change-card/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`C1`, `C2`): Write offline unit tests for `filter_logs`, CLI `logs` filters, and in-chat slash commands**
  - Files: `tests/test_logs.py`, `tests/test_agent.py`
  - Done when: `test_C2a_*`, `test_C2b_*`, and `test_C1a_*` are added and fail before implementation.

- [x] **Task 2 (`C1`, `C2`): Implement `filter_logs` in `copilot/logs.py` and `--level` / `--event` + `/help`, `/tickets`, `/refunds` in `copilot/cli.py`**
  - Files: `copilot/logs.py`, `copilot/cli.py`
  - Done when: All new and existing tests pass via `uv run pytest -v`.

- [x] **Task 3 (`C1`, `C2`): Verify CLI and finalize spec status**
  - Files: `specs/06-client-change-card/spec.md`, `specs/06-client-change-card/tasks.md`
  - Run `uv run pytest -v` and smoke-test `uv run python -m copilot.cli logs --level WARNING --last 5`.
  - Set `specs/06-client-change-card/spec.md` Status to `Done` and tick all tasks.
