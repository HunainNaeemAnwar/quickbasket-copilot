# Tasks: Staff Web Page (Password-Protected)

- Feature: 14 Staff web page (Phase 2, Bonus)
- Plan: `specs/14-staff-web-page/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`ST1`–`ST7`): Write offline tests for staff auth, session isolation, tickets, and refund actions**
  - Files: `tests/test_api.py`
  - Cover `POST /api/staff/login` (`200`, `401`, `429` lockout, `503` unset password), `POST /api/staff/logout`, cross-role token isolation, `GET /api/staff/tickets` (overdue-first + SLA), `GET /api/staff/tickets/{id}`, `reply`, `status`, `approve`, `reject`, and zero password/token leaks in logs.
  - Done when: new tests in `tests/test_api.py` are written and fail before the backend implementation.

- [x] **Task 2 (`ST1`–`ST7`): Implement staff password setting and `/api/staff/*` endpoints**
  - Files: `.env.example`, `copilot/api.py`
  - Add `STAFF_PASSWORD=` to `.env.example`, `staff_password` parameter to `create_app`, `_require_staff_session`, and all `/api/staff/*` routes.
  - Done when: `uv run pytest tests/test_api.py -v` passes offline.

- [x] **Task 3 (`ST1`–`ST8`): Implement `/staff` Next.js page, login form, and staff dashboard**
  - Files: `web/src/lib/api.ts`, `web/src/components/StaffLoginForm.tsx`, `web/src/components/StaffDashboard.tsx`, `web/src/app/staff/page.tsx`
  - Implement typed staff API calls, password login screen, overdue-first ticket queue with `OVERDUE` & `SLA:<hours>h` badges, ticket detail view, reply, status update, and refund approve/reject actions.
  - Done when: `cd web && npm run lint && npm run build` passes cleanly with zero secrets in `web/`.

- [x] **Task 4: Full regression check & finalize spec**
  - Files: `specs/14-staff-web-page/spec.md`, `specs/14-staff-web-page/tasks.md`
  - Run `uv run pytest -v` and `cd web && npm run lint && npm run build`, tick all tasks, and mark `specs/14-staff-web-page/spec.md` Status as `Done`.
