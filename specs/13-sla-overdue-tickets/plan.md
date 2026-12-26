# Plan: SLA Reply-Time Targets & Overdue Sorting

- Feature: 13 SLA reply-time targets & overdue sorting (Phase 2, Bonus)
- Spec: `specs/13-sla-overdue-tickets/spec.md`

## 1. Architecture & Touchpoints
1. **`copilot/tickets.py` (`SLA1`–`SLA4`, `SLA6`)**
   - Define `SLA_HOURS: dict[str, int] = {"urgent": 1, "high": 4, "normal": 24, "low": 48}`.
   - Implement `compute_sla_info(created_at: str, priority: str, status: str, now: datetime | None = None) -> dict[str, Any]`:
     - Parse `created_at` ISO timestamp, compute `sla_hours = SLA_HOURS.get(priority, 24)` and `sla_due_at = created_dt + timedelta(hours=sla_hours)`.
     - Return `is_overdue = False` when `status in ("resolved", "closed")`, otherwise `current_now > sla_due_at`.
   - Extend `TicketDesk._row_to_dict(row, now=None)` so `get()` and `open_tickets()` include `sla_hours`, `sla_due_at` (ISO-8601 UTC string), and `is_overdue`.
   - Update `TicketDesk.open_tickets(now: datetime | None = None)` to evaluate SLA against `now` (defaulting to current UTC time) and sort by:
     1. `not t["is_overdue"]` (overdue first)
     2. `_PRIORITY_RANK.get(t["priority"], 3)` (`urgent` -> `high` -> `normal` -> `low`)
     3. `t["created_at"]` ascending, then `seq` ascending
   - Keep `for_customer()` strictly limited to the 5 public `T10` fields.

2. **`copilot/cli.py` (`SLA5`)**
   - Update `staff tickets` output line to include `SLA:{t['sla_hours']}h` and `[OVERDUE]` when `t["is_overdue"]` is `True`.

## 2. Verification Strategy
- Write offline unit tests first in `tests/test_tickets.py` covering `SLA1`–`SLA6` using `TicketDesk(":memory:")`, explicit `created_at` / `now` timestamps, and `capsys` for CLI output.
- Run `uv run pytest -v` after each task to confirm zero regressions across all Phase 1 and Phase 2 tests.
