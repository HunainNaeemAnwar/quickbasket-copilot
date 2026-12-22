# Spec: FastAPI Backend (Bonus)

- Feature: 07 FastAPI backend
- Status: In Progress

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Expose the QuickBasket Support Copilot over HTTP so a web UI or external client can run support chats, handle refund approvals, triage incoming customer messages, inspect orders/products/tickets/refunds, and view audit logs—while preserving every store rule (`R1`–`R18`), guardrail (`G1`–`G10`), triage rule (`R19`–`R23`), and logging rule (`L1`–`L8`).

## 2. User stories
- As a support staff member using a web client, I want to send a customer message to a chat endpoint and receive the copilot's reply (or a refund approval request) with a `thread_id` so multi-turn conversations stay isolated per chat.
- As a support staff member, I want to submit an `approve` or `reject` decision with a reason to resume a paused refund request so money never moves without human approval.
- As a support lead, I want endpoints to triage a message, look up orders/products/tickets/refunds, and inspect filtered audit logs and log summaries.

## 3. Rules

- **B1 (Health & Store Read Endpoints):**
  - A health endpoint returns service status (`"ok"`) and the store's current date (`STORE_TODAY`).
  - An order lookup endpoint normalizes the order ID (`R1`) and returns the masked order (`R2`–`R4`), or `404` when not found.
  - A product search endpoint returns up to 5 matching products (`R6`).
  - Ticket and refund list endpoints return all tickets and refunds recorded in the current store (`R18`).

- **B2 (Chat Endpoint):**
  - Accepts a customer `message` and an optional `thread_id` (generates a new `thread_id` if omitted).
  - Logs `message_in` (masked, max 500 chars) and runs the copilot agent with all guardrails (`G1`–`G9`).
  - If the agent pauses for `issue_refund` human approval (`G8`), returns `status: "approval_required"`, the `thread_id`, `tools_used`, and `pending_approvals` (tool name and arguments).
  - Otherwise logs `message_out` (masked, max 500 chars) and returns `status: "ok"`, `thread_id`, `reply`, and `tools_used`.

- **B3 (Human-in-the-Loop Approval Endpoint):**
  - Accepts `thread_id` and a non-empty list of `decisions` (`approve` or `reject`, plus optional `reason`).
  - Logs each `approval` decision (`L6`) with `tool`, `decision`, and `reason`.
  - Resumes the paused agent run for that `thread_id`, logs `message_out` when a reply is produced, and returns `status` (`"ok"` or `"approval_required"` if another approval is needed), `thread_id`, `reply`, `tools_used`, and `pending_approvals`.

- **B4 (Triage Endpoint):**
  - Accepts a customer `message` and returns the structured triage result (`category`, `priority`, `language`, `order_id`, `summary`, `needs_human`) after applying deterministic priority and order ID rules (`R19`–`R23`).

- **B5 (Audit Log Endpoints):**
  - A log summary endpoint returns the 8-counter summary (`L7`).
  - A log query endpoint supports optional `level`, `event`, and `last` filters (`C2`) and returns matching log entries.

- **B6 (Decoupling & Isolation):**
  - No global mutable state for tickets, refunds, or chats; dependencies (model, store, log path) are injected via an app factory so tests run completely offline without `.env` or real API calls.
  - Importing the API module or calling non-AI endpoints does not require an API key.

## 4. Acceptance Criteria
1. `B1`: `GET /health`, `GET /orders/{order_id}` (valid + 404), `GET /products?q=...`, `GET /tickets`, and `GET /refunds` return accurate responses with masked PII.
2. `B2`: `POST /chat` handles normal turns, preserves multi-turn memory per `thread_id`, blocks jailbreaks/empty/long inputs (`G1`–`G3`), masks PII (`G7`), and logs `message_in`/`message_out`.
3. `B2` & `B3`: `POST /chat` pauses on `issue_refund` with `status: "approval_required"`, and `POST /chat/approve` resumes on both `approve` (records refund) and `reject` (refuses refund politely) while logging `approval`.
4. `B4`: `POST /triage` returns structured triage output and enforces safety/legal escalation rules (`R20`–`R23`).
5. `B5`: `GET /logs/summary` and `GET /logs` with `level`, `event`, and `last` filters match `summarize_logs` and `filter_logs`.
6. `B6`: All existing tests and new API tests pass offline with zero real API calls.
