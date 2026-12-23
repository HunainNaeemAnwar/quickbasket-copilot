# Plan: Tickets, Handover, SQLite Persistence & Staff Desk

- Feature: 10 Tickets, handover, SQLite persistence & staff desk (Phase 2, Feature 6)
- Spec: `specs/10-tickets-handover/spec.md`

## 1. Architecture & Touchpoints
1. **`copilot/store.py` (`X3`, `R13`)**
   - Extend `Store.__init__(self, data_dir="data", today=None, db_path=None)`.
   - When `db_path` is provided, create parent directories if needed, initialize `store_refunds` and `store_tickets` tables in SQLite, load existing rows on startup (rebuilding `_refunds`, `_refunded_lines`, `_tickets`), and insert new rows on `issue_refund` and `create_ticket`.
   - Keep `db_path=None` strictly in-memory for Phase 1 compatibility.

2. **`copilot/tickets.py` (`T1–T11`)**
   - Define `REASONS`, `STATUSES`, `MOVES`, and `_PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "urgent": 3}`.
   - Implement `detect_handover(text)` reusing `_SAFETY_WORDS_RE` and `_LEGAL_PUBLIC_RE` from `copilot.triage`, followed by whitespace-normalized `T5` human-request phrase matching.
   - Implement `TicketDesk(db_path=":memory:")`:
     - Maintain a persistent connection for `:memory:` and per-DB file setup for file paths.
     - `create(...)`: validate `reason` and `summary` (1–200 chars), mask PII and truncate `chat_summary` to 500 chars, compute priority `max(REASONS[reason], given_priority)`, deduplicate open tickets per `(customer_id, order_id)` or `(customer_id, reason)` when `order_id is None` (appending to `internal_note` and returning `existing: True`), or insert a new `T-XXXX` ticket.
     - `get(ticket_id)`, `for_customer(customer_id)` (5 public fields only), `open_tickets()` (urgent-first then oldest-first), `set_status(ticket_id, status)` (`MOVES` validation), `reply(ticket_id, text)` (sets `waiting_on_customer`), and `add_note(ticket_id, text)`.
   - Implement `approve_refund_ticket(desk, store, ticket_id)` (re-runs `store.issue_refund`, resolves ticket on success, returns error without paying on failure) and `reject_refund_ticket(desk, ticket_id, reason)` (replies with reason and resolves ticket).

3. **Triage, Customer Agent, API & CLI Wiring (`X4`, `T6`, `T9`, `T11`, `T12`, `T13`)**
   - `copilot/customer_agent.py`: run `triage_message` (guarded by `try/except` so triage failure never drops a ticket) when creating tickets, merge higher priority, and emit `T12` log events (`ticket_created`, `refund_paid`, `refund_ticket`).
   - `copilot/api.py`: wire `Store(db_path=...)` when `store=None`, use `copilot.tickets.TicketDesk` and `detect_handover`, and ensure handover tickets in `/api/chat` are triaged safely and formatted with `T9`.
   - `copilot/cli.py`: add `staff` subcommands (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) using `DB_PATH` (`db/quickbasket.db`), `Store(db_path=...)`, and `TicketDesk(db_path=...)`, logging `ticket_updated` and `refund_paid`.

## 2. Verification Strategy
- Write offline tests first in `tests/test_store.py`, `tests/test_tickets.py`, `tests/test_customer_agent.py`, and `tests/test_api.py` using `tmp_path` SQLite files and `tests/fakes.py`.
- Run `uv run pytest -v` after each implementation step to confirm zero regressions and 100% offline pass.
