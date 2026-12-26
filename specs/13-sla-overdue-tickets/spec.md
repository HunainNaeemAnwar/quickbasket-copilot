# Spec: SLA Reply-Time Targets & Overdue Sorting

- Feature: 13 SLA reply-time targets & overdue sorting (Phase 2, Bonus)
- Status: Done

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Give every QuickBasket support ticket a clear reply-time target (SLA) based on its priority, and automatically surface overdue open tickets at the top of the staff queue so urgent or long-waiting customers are never buried.

## 2. User stories
- As a support staff member, I want overdue open tickets to appear first when I list open tickets in the terminal, so I handle missed-SLA customers before newer requests.
- As a support staff member, I want to see each ticket's SLA target hours and whether it is overdue when viewing the ticket list or opening a ticket's details, so I know how urgently to respond.
- As a support lead, I want reply-time targets to scale automatically by priority (`urgent` 1 hour, `high` 4 hours, `normal` 24 hours, `low` 48 hours) and stop flagging tickets as overdue once they are resolved or closed.
- As a customer, I want my existing ticket view (`My tickets`) to remain private and unchanged without exposing internal SLA tracking or staff-only fields.

## 3. Rules

### Reply-Time Targets
- **SLA1 (Priority Targets):** Each priority has a fixed reply-time target measured from the ticket's creation time:
  - `urgent`: **1 hour**
  - `high`: **4 hours**
  - `normal`: **24 hours**
  - `low`: **48 hours**
- **SLA2 (SLA Metadata on Staff Views):** Every ticket returned to staff (single ticket detail and open ticket list) includes:
  - `sla_hours`: the target hours for its priority
  - `sla_due_at`: the UTC timestamp when the ticket becomes overdue (`created_at + sla_hours`)
  - `is_overdue`: `True` when the ticket is not `resolved`/`closed` and current time is past `sla_due_at`, otherwise `False`
- **SLA3 (Resolved & Closed Tickets):** Tickets with status `resolved` or `closed` are never marked overdue (`is_overdue = False`).

### Queue Ordering & Staff Terminal Display
- **SLA4 (Overdue-First Sorting):** Open tickets are sorted in this order:
  1. Overdue tickets first (`is_overdue = True` before `False`)
  2. Higher priority first (`urgent` -> `high` -> `normal` -> `low`)
  3. Oldest first (earliest creation time, then sequence order)
  - When no open tickets are overdue, the order is identical to the Phase 2 `T11` order.
- **SLA5 (Staff Terminal Output):** Listing open tickets in the staff terminal displays each ticket's SLA target (e.g., `1h`, `24h`) and a clear `OVERDUE` label when overdue.

### Compatibility & Privacy
- **SLA6 (Backward Compatibility):** Customer-facing ticket lists (`for_customer`) continue returning only public fields (`ticket_id`, `status`, `summary`, `order_id`, `staff_reply`). All existing Phase 1 and Phase 2 contracts and tests continue working without regression.

## 4. Acceptance Criteria
1. **SLA1–SLA3:** Tickets created with `urgent`, `high`, `normal`, and `low` priorities compute `sla_hours` (1, 4, 24, 48), accurate `sla_due_at`, and `is_overdue = False` when within target or when `resolved`/`closed`.
2. **SLA4:** An overdue `normal` or `low` open ticket sorts ahead of a non-overdue `urgent` open ticket; among two overdue tickets (or two non-overdue tickets), `urgent` > `high` > `normal` > `low`, then oldest first.
3. **SLA5:** The staff terminal open-tickets command displays the SLA target and marks overdue tickets clearly with `OVERDUE`.
4. **SLA6:** Customer ticket views and all existing Phase 1 & Phase 2 tests pass offline without regression.
