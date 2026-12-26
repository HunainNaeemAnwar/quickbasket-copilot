# Spec: Staff Web Page (Password-Protected)

- Feature: 14 Staff web page (Phase 2, Bonus)
- Status: Draft

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Provide a password-protected staff web page so QuickBasket support staff can view open tickets (with overdue and SLA indicators), read full ticket context, reply to customers, update ticket statuses, and approve or reject refund tickets directly from the browser—without exposing the staff password or any secrets in the frontend.

## 2. User stories
- As a support staff member, I want to log in on a dedicated staff page using the staff password configured in backend settings, so only authorized staff can manage tickets and refunds.
- As a support staff member, I want to see open tickets ordered overdue-first with SLA targets and priority badges, so I can handle urgent or overdue customers immediately.
- As a support staff member, I want to inspect a ticket's full details (summary, order ID, chat summary, internal notes, and refund request details) before taking action.
- As a support staff member, I want to send a reply to the customer, change a ticket's status, or approve/reject a refund ticket from the web UI, so I don't have to switch to the terminal CLI.
- As a security-conscious lead, I want staff sessions and customer sessions strictly separated, failed staff logins rate-limited, and zero passwords or secrets stored in the browser code.

## 3. Rules

### Authentication & Session Isolation
- **ST1 (Staff Password Login):** The staff page opens with a password login screen. The backend verifies the submitted password against the configured staff password using constant-time comparison.
  - If the staff password is not configured in settings, login is rejected cleanly (`503`).
  - Wrong passwords return `401` with a clear error message.
  - 5 failed login attempts within 10 minutes trigger a temporary lockout (`429`).
- **ST2 (Session Isolation):** Staff authentication issues a staff session token stored separately from customer session tokens. Customer tokens cannot access any staff endpoints (`401`), and staff tokens cannot access customer endpoints (`401`). Logging out invalidates the staff token and clears local browser session state.

### Ticket Queue & Detail Inspection
- **ST3 (Overdue-First Open Ticket Queue):** The staff dashboard fetches open tickets ordered overdue-first, then by priority (`urgent` > `high` > `normal` > `low`), then oldest first, displaying each ticket's `ticket_id`, `status`, `priority`, `sla_hours`, and `OVERDUE` badge when overdue.
- **ST4 (Full Ticket Context):** Selecting a ticket displays its full details: `customer_id`, `order_id`, `category`, `reason`, `summary`, `chat_summary`, `internal_note`, `staff_reply`, `sla_hours`, `sla_due_at`, `is_overdue`, and `refund` details (if present).

### Staff Actions
- **ST5 (Reply & Status Updates):** Staff can submit a non-empty reply to a ticket (setting status to `waiting_on_customer`) and update a ticket's status according to allowed status transitions. Invalid transitions or empty replies return clear `400` errors.
- **ST6 (Refund Approval & Rejection):** For refund tickets, staff can:
  - **Approve** the refund, which runs all deterministic store refund rules (`Store.issue_refund`) and resolves the ticket on success, or returns a clear error without paying if ineligible.
  - **Reject** the refund with a non-empty reason, which records the staff reply and resolves the ticket.

### Security, Logging & UI
- **ST7 (No Secrets & Safe Logging):** The staff password and session tokens are never included in frontend code, API responses (other than the login token itself), or audit logs. All staff actions (`staff_login`, `staff_reply`, `staff_status`, `refund_approved`, `refund_rejected`) are logged with PII masked.
- **ST8 (Responsive Staff UI):** The staff page renders cleanly on both desktop and mobile viewports without horizontal overflow and includes a **Log out** button.

## 4. Acceptance Criteria
1. **ST1:** Unauthenticated visitors see the staff password login screen; wrong password returns `401`, missing config returns `503`, and 5 failures in 10 minutes return `429`.
2. **ST2:** Staff tokens and customer tokens are strictly isolated across all endpoints; logging out invalidates the staff session.
3. **ST3–ST4:** Open tickets display overdue-first with `OVERDUE` and `SLA:<hours>h` badges, and selecting a ticket shows its full details including `refund` and `internal_note`.
4. **ST5–ST6:** Staff can reply to tickets, change statuses, and approve/reject refund tickets from the web UI with all business rules enforced.
5. **ST7–ST8:** Zero passwords or API keys exist in frontend files or audit logs; `uv run pytest`, `npm run lint`, and `npm run build` pass cleanly.
