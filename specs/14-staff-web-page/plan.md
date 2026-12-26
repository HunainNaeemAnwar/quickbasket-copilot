# Plan: Staff Web Page (Password-Protected)

- Feature: 14 Staff web page (Phase 2, Bonus)
- Spec: `specs/14-staff-web-page/spec.md`

## 1. Architecture & Touchpoints

1. **Configuration (`.env.example`, `copilot/api.py`)**
   - Add `STAFF_PASSWORD=` to `.env.example`.
   - Extend `create_app(..., staff_password: str | None = None)` so tests can inject a password directly without reading `.env`, while production reads `os.getenv("STAFF_PASSWORD", "")`.

2. **Backend Staff API (`copilot/api.py`)**
   - Add Pydantic request models: `StaffLoginRequest`, `StaffReplyRequest`, `StaffStatusRequest`, `StaffRejectRequest`.
   - Add separate session state: `app.state.staff_sessions: dict[str, dict[str, str]]` and `app.state.staff_failed_logins: list[float]`, plus `_require_staff_session(app, authorization)` helper.
   - Endpoints:
     - `POST /api/staff/login`: check lockout (5 failures / 10 min -> `429`), check configured password (`503` if empty), verify with `secrets.compare_digest` (`401` on mismatch), issue `secrets.token_urlsafe(32)` token, log `staff_login`.
     - `POST /api/staff/logout`: invalidate staff token.
     - `GET /api/staff/tickets`: return `{"tickets": desk.open_tickets()}` (overdue-first + SLA fields).
     - `GET /api/staff/tickets/{ticket_id}`: return `desk.get(ticket_id)` or `404`.
     - `POST /api/staff/tickets/{ticket_id}/reply`: validate non-empty text, call `desk.reply(ticket_id, text)`, return updated ticket, log `staff_reply`.
     - `POST /api/staff/tickets/{ticket_id}/status`: call `desk.set_status(ticket_id, status)`, return `400` on invalid transition or `404` if missing, log `staff_status`.
     - `POST /api/staff/tickets/{ticket_id}/approve`: call `approve_refund_ticket(desk, app.state.store, ticket_id)`, return `400` on failure or `{"ok": True, "refund_id", "amount", "ticket"}` on success, log `approval`.
     - `POST /api/staff/tickets/{ticket_id}/reject`: validate non-empty reason, call `reject_refund_ticket(desk, ticket_id, reason)`, return `{"ok": True, "ticket"}`, log `approval`.

3. **Frontend Staff UI (`web/`)**
   - `web/src/lib/api.ts`: add typed staff interfaces (`StaffLoginResponse`, `StaffTicket`, `StaffApproveResponse`, `StaffRejectResponse`) and API functions (`staffLogin`, `staffLogout`, `getStaffTickets`, `getStaffTicket`, `replyStaffTicket`, `updateStaffTicketStatus`, `approveStaffRefund`, `rejectStaffRefund`).
   - `web/src/components/StaffLoginForm.tsx`: password-only login form with clear `401`/`429`/`503` error display and link back to customer chat (`/`).
   - `web/src/components/StaffDashboard.tsx`: responsive 2-column desktop / stacked mobile layout with open ticket list (overdue-first, `OVERDUE` & `SLA:<hours>h` badges), ticket detail view, reply form, status selector, and refund approve/reject controls.
   - `web/src/app/staff/page.tsx`: `useSyncExternalStore` session wrapper using `sessionStorage` key `qb_staff_session` rendering `StaffLoginForm` or `StaffDashboard`.

## 2. Verification Strategy
- Write offline FastAPI `TestClient` tests in `tests/test_api.py` covering `ST1`–`ST7` using `TicketDesk(":memory:")`, `Store`, and `tmp_path` log files.
- Run `uv run pytest -v` to verify all Phase 1, Phase 2, and new staff tests pass offline.
- Run `cd web && npm run lint && npm run build` and verify zero secrets/passwords in `web/` and `logs/`.
