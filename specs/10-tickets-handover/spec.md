# Spec: Tickets, Handover, SQLite Persistence & Staff Desk

- Feature: 10 Tickets, handover, SQLite persistence & staff desk (Phase 2, Feature 6)
- Status: In Progress

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Persist QuickBasket refunds and support tickets in a durable SQLite database, detect customer handover triggers (safety, legal, human requests), deduplicate and triage incoming tickets, and give support staff terminal commands to view, reply to, update, approve, or reject tickets—without weakening Phase 1 rules or allowing customers to approve refunds or mutate ticket statuses.

## 2. User stories
- As a customer, I want my support tickets and refund requests saved reliably so they survive server restarts and I can check their status and staff replies.
- As a customer, when I report an urgent safety issue, legal threat, or ask for a human agent, I want a ticket created automatically and to receive its number, status, and response expectation.
- As a support staff member, I want to list open tickets prioritized by urgency and age, inspect full details including internal notes, reply to customers, update ticket statuses, and approve or reject refund tickets from the terminal.
- As a store owner, I want every approved refund ticket to re-verify all refund eligibility rules before paying, and every item line to remain refundable at most once even across restarts.

## 3. Rules

### Persistence & Refund Continuity
- **X3 (SQLite Persistence for Store):** `Store` accepts an optional database path. When provided, refunds and Phase 1 tickets are saved to SQLite and reloaded on restart so `R13` (no double refunds) and sequential IDs persist across restarts. When omitted, Phase 1 in-memory behavior is unchanged.
- **T1 (SQLite Ticket Desk):** Customer support tickets are stored in a SQLite database file (`DB_PATH` in settings, or `:memory:` in tests).
- **T2 (Ticket Schema):** Every ticket has: `ticket_id` (`T-0001`), `customer_id`, `order_id` (optional), `category`, `priority`, `status`, `reason`, `summary` (1–200 chars), `chat_summary` (PII-masked, max 500 chars), `created_at`, `updated_at`, `staff_reply`, `internal_note`, and optional refund fields (`sku`, `amount`, `refund_reason`).

### Status Lifecycle & Handover
- **T3 (Status State Machine):**
  - `open` -> `in_progress`, `waiting_on_customer`, `resolved`
  - `in_progress` -> `waiting_on_customer`, `resolved`
  - `waiting_on_customer` -> `in_progress`, `resolved`
  - `resolved` -> `closed`, `in_progress`
  - `closed` -> final (no transitions allowed)
- **T4 (Handover Reasons & Default Priorities):**
  - `not_found`: `normal`
  - `asked_for_human`: `normal`
  - `refund_review`: `high`
  - `safety`: `urgent`
  - `legal`: `high`
  - `chat_flagged`: `high`
  - `tool_error`: `normal`
- **T5 (Human-Request Detection):** `detect_handover(text)` checks in strict order: `safety` (R21), `legal` (R22), `asked_for_human` (`human`, `real person`, `talk to someone`, `talk to a person`, `customer care`, `manager`, `agent se baat`, `insaan se baat`, `kisi se baat`, `banday se baat`, case- and whitespace-insensitive), or `None`.
- **T6 & X4 (Ticket Triage):** Every new customer ticket is triaged (`category`, `priority`, `language`, `order_id`, `summary`, `needs_human`) using `triage_message`. The higher priority of `T4` and triage is kept. If triage fails, the ticket keeps its reason's defaults so no ticket is lost.
- **T7 (Deduplication):** A customer has at most one open ticket (`status` not `resolved` or `closed`) per `order_id` (or per `reason` when `order_id` is `None`). A duplicate handover appends a note to the existing ticket and returns `existing: True` with the same `ticket_id`.

### Refunds, Customer Visibility & Staff Desk
- **T8 & T11 (Refund Ticket Approval/Rejection):**
  - Approving a refund ticket re-runs `store.issue_refund` (all `R7–R14` rules). If eligible, it pays, resolves the ticket, and returns `{"ok": True, "refund_id", "amount"}`. If ineligible, nothing is paid and `{"ok": False, "error"}` is returned.
  - Rejecting a refund ticket saves the staff reply with the reason and marks the ticket `resolved`.
- **T9 (Customer Confirmation):** When a ticket is created or found during chat, the reply ends with its `ticket_id`, `status`, and `"Our team replies within 24 hours."`.
- **T10 (Customer Ticket View):** `for_customer(customer_id)` returns only that customer's tickets with only `ticket_id`, `status`, `summary`, `order_id`, and `staff_reply`—never `internal_note` or other customers' tickets.
- **T11 (Staff Terminal Desk):** Staff can list open tickets (urgent first, then oldest first), view one ticket's full details, reply (setting status to `waiting_on_customer`), change status (`T3`), and approve or reject refund tickets.
- **T12 (Audit Logs):** Log events `ticket_created`, `ticket_updated`, `escalated` (with `reason`), `refund_paid`, and `refund_ticket` with `customer_id` and masked PII.
- **T13 (Customer Isolation):** Customers can never approve refunds or change ticket statuses via API or assistant tools.

## 4. Acceptance Criteria
1. `X3`, `R13`: `Store(..., db_path=...)` persists refunds and Phase 1 tickets across restarts and blocks duplicate refunds after restart.
2. `T1`–`T5`: `TicketDesk` persists tickets in SQLite, enforces `T3` status moves, and `detect_handover` matches `safety` > `legal` > `asked_for_human` > `None`.
3. `T6`, `X4`, `T7`: New tickets are triaged safely with fallback on error, keep the higher priority, and deduplicate open tickets by `(customer_id, order_id)` or `(customer_id, reason)`.
4. `T10`, `T11`, `T13`: `for_customer` hides `internal_note`; `open_tickets` sorts urgent-first then oldest-first; `approve_refund_ticket` re-checks `R7–R14`; `reject_refund_ticket` resolves with reason; customers cannot approve or mutate status.
5. `T9`, `T11`, `T12`: CLI `staff` commands (`tickets`, `ticket`, `reply`, `status`, `approve`, `reject`) and `/api/chat` handover wiring work end-to-end and emit `T12` log events.
6. All Phase 1 and Phase 2 tests pass offline via `uv run pytest`.
