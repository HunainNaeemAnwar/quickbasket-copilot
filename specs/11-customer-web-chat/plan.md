# Plan: Customer Web Chat (Next.js)

- Feature: 11 Customer web chat (Phase 2, Feature 7)
- Spec: `specs/11-customer-web-chat/spec.md`

## 1. Architecture & Stack
- **Frontend (`web/`):** Next.js (App Router, TypeScript, Tailwind CSS) running on `http://localhost:3000`.
- **Backend (`copilot/api.py`):** Existing FastAPI app running on `http://localhost:8000` with `CORSMiddleware` configured for `FRONTEND_ORIGIN=http://localhost:3000`.
- **Environment:** `web/.env.example` defines `NEXT_PUBLIC_API_URL=http://localhost:8000`. No API keys (`GOOGLE_API_KEY`, `PINECONE_API_KEY`, etc.) or internal prompts are ever placed in `web/` (`W8`, `G18`).

## 2. Modules & Files
- `web/.env.example` — Documents `NEXT_PUBLIC_API_URL`.
- `web/src/lib/api.ts` — Typed HTTP client for:
  - `POST /api/login` (`{ customer_id, last4 }` → `{ token, customer_id, name }`)
  - `POST /api/logout` (`Authorization: Bearer <token>`)
  - `POST /api/chat` (`{ chat_id, message }` → `{ chat_id, reply, sources, ticket }`)
  - `GET /api/tickets` (`{ tickets }`)
  - Clean error handling for `401` (invalid credentials / expired session), `429` (login lockout / chat rate limit), and network failures.
- `web/src/components/LoginForm.tsx` — Login screen (`W1`) with `customer_id`, `last4`, loading state, and inline error banner.
- `web/src/components/ChatWorkspace.tsx` — Main authenticated view:
  - Header with customer name/ID, **"My tickets"** toggle, **"Talk to a person"** (`W6`), **"New chat"** (`W7`), and **"Log out"** (`W7`).
  - Message list showing user/assistant bubbles, `"typing…"` indicator + disabled Send button during requests (`W2`), `sources` chips (`W3`), and `ticket_id` + `status` badge (`W4`).
  - Mobile-first responsive layout (`375px`+ without horizontal overflow, `W8`).
- `web/src/components/TicketsPanel.tsx` — **"My tickets"** view (`W5`) displaying `ticket_id`, `status`, `summary`, `order_id`, and `staff_reply` with refresh support.
- `web/src/app/page.tsx` — Coordinates auth state (`sessionStorage`), chat thread ID (`chat_id`), and active view.

## 3. Verification
- `cd web && npm run lint && npm run build` passes with zero errors.
- Confirm zero secrets/API keys exist in `web/` (`G18`).
- `uv run pytest` passes with zero regressions on backend/Phase 1 & Phase 2 tests.
