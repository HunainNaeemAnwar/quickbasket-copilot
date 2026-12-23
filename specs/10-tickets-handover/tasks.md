# Tasks: Tickets, Handover, SQLite Persistence & Staff Desk

- Feature: 10 Tickets, handover, SQLite persistence & staff desk (Phase 2, Feature 6)
- Plan: `specs/10-tickets-handover/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`X3`, `R13`): Add SQLite persistence tests & implement `Store(..., db_path=...)`**
  - Files: `tests/test_store.py`, `copilot/store.py`
  - Test refund and ticket persistence across `Store` restarts and `R13` double-refund blocking after restart.
  - Implement optional `db_path` SQLite persistence in `copilot/store.py` without changing `db_path=None` behavior.
  - Done when: `uv run pytest tests/test_store.py -v` passes.

- [x] **Task 2 (`T1`–`T11`, `R14`): Write offline tests for `copilot/tickets.py` in `tests/test_tickets.py`**
  - Files: `tests/test_tickets.py`
  - Cover `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk` (`create`, `get`, `for_customer`, `open_tickets`, `set_status`, `reply`, `add_note`, `T7` deduplication), `approve_refund_ticket`, and `reject_refund_ticket`.
  - Done when: `tests/test_tickets.py` is written and fails before `copilot/tickets.py` exists.

- [x] **Task 3 (`T1`–`T11`, `R14`): Implement `copilot/tickets.py`**
  - Files: `copilot/tickets.py`
  - Implement `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk`, `approve_refund_ticket`, and `reject_refund_ticket`.
  - Done when: `uv run pytest tests/test_tickets.py -v` passes offline.

- [x] **Task 4 (`X4`, `T6`, `T9`, `T11`, `T12`, `T13`): Wire triage, `api.py` persistence, and `cli.py` staff commands**
  - Files: `copilot/customer_agent.py`, `copilot/api.py`, `copilot/cli.py`, `tests/test_tickets.py`, `tests/test_customer_agent.py`, `tests/test_api.py`
  - Add safe `triage_message` integration on new tickets, wire `Store(db_path=...)` in `api.py`, and add `staff` CLI commands (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) with `T12` logging.
  - Run `uv run pytest -v` and mark `specs/10-tickets-handover/spec.md` Status as `Done`.
