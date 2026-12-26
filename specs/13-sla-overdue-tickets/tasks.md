# Tasks: SLA Reply-Time Targets & Overdue Sorting

- Feature: 13 SLA reply-time targets & overdue sorting (Phase 2, Bonus)
- Plan: `specs/13-sla-overdue-tickets/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`SLA1`–`SLA6`): Write offline tests for SLA targets, overdue sorting, and CLI display**
  - Files: `tests/test_tickets.py`
  - Cover `SLA_HOURS` (1h, 4h, 24h, 48h), `compute_sla_info`, `get()` / `open_tickets()` SLA fields, overdue-first sorting (`normal`/`low` overdue ahead of `urgent` non-overdue), `resolved`/`closed` non-overdue behavior, `for_customer()` field isolation, and `staff tickets` `[OVERDUE]` CLI output.
  - Done when: `tests/test_tickets.py` has the new tests written and fails before the implementation.

- [x] **Task 2 (`SLA1`–`SLA4`, `SLA6`): Implement SLA targets and overdue-first sorting in `copilot/tickets.py`**
  - Files: `copilot/tickets.py`
  - Add `SLA_HOURS`, `compute_sla_info`, SLA fields in `_row_to_dict()`, and overdue-first sorting in `open_tickets(now=None)`.
  - Done when: `uv run pytest tests/test_tickets.py -v` passes offline.

- [x] **Task 3 (`SLA5`): Display SLA target and `[OVERDUE]` badge in `copilot/cli.py`**
  - Files: `copilot/cli.py`
  - Update `staff tickets` formatting to show `SLA:<hours>h` and `[OVERDUE]` for overdue tickets.
  - Run `uv run pytest -v` and mark `specs/13-sla-overdue-tickets/spec.md` Status as `Done`.
