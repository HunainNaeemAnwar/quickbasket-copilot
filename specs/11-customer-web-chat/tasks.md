# Tasks: Customer Web Chat (Next.js)

- Feature: 11 Customer web chat (Phase 2, Feature 7)
- Plan: `specs/11-customer-web-chat/plan.md`

> Each task takes 30 minutes or less. Tick [x] only when the check passes.

- [x] **Task 1: Scaffold Next.js app in `web/`**
  - Files: `web/` (Next.js App Router + TypeScript + Tailwind CSS), `web/.env.example`, `.gitignore` (if needed for `web/.next` / `web/node_modules`)
  - Initialize Next.js in `web/`, configure `NEXT_PUBLIC_API_URL=http://localhost:8000` in `web/.env.example`, and verify `npm run build` succeeds.
  - Done when: `cd web && npm run build` exits 0.

- [x] **Task 2 (`W1`, `W8`, `G18`): Implement API client and Login screen**
  - Files: `web/src/lib/api.ts`, `web/src/components/LoginForm.tsx`, `web/src/app/page.tsx`
  - Implement typed API calls (`login`, `logout`, `sendChat`, `getMyTickets`), `sessionStorage` session handling, and Login screen with clear `401`/`429` error display.
  - Done when: `cd web && npm run lint && npm run build` passes and login UI handles success, `401`, and `429` cleanly.

- [x] **Task 3 (`W2`, `W3`, `W4`, `W6`, `W7`): Implement Chat UI, Sources, Ticket badge, Handover & Session controls**
  - Files: `web/src/components/ChatWorkspace.tsx`, `web/src/app/page.tsx`
  - Implement chat message list, disabled Send button + `"typing…"` indicator (`W2`), `sources` display (`W3`), `ticket_id` + `status` badge (`W4`), **"Talk to a person"** (`W6`), **"New chat"** (`W7`), and **"Log out"** (`W7`).
  - Done when: `cd web && npm run lint && npm run build` passes and all chat/session flows work cleanly.

- [x] **Task 4 (`W5`, `W8`): Implement "My tickets" view & mobile responsiveness**
  - Files: `web/src/components/TicketsPanel.tsx`, `web/src/components/ChatWorkspace.tsx`
  - Implement **"My tickets"** list (`ticket_id`, `status`, `summary`, `order_id`, `staff_reply`) and verify responsive layout at mobile (`375px`) and desktop widths.
  - Done when: `cd web && npm run lint && npm run build` passes with clean mobile/desktop layout.

- [x] **Task 5: Security check, regression tests & finalize spec**
  - Files: `specs/11-customer-web-chat/spec.md`, `specs/11-customer-web-chat/tasks.md`
  - Verify zero API keys/secrets in `web/` (`G18`), run `cd web && npm run lint && npm run build`, run `uv run pytest`, and mark `specs/11-customer-web-chat/spec.md` Status as `Done`.
