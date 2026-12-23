# Spec: Customer Agent & Backend API

- Feature: 09 Customer agent and backend (Phase 2, Feature 5)
- Status: Draft

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Provide an authenticated customer-facing AI assistant and HTTP API so QuickBasket customers can log in securely, ask help-center questions with cited sources, inspect only their own orders and tickets, request eligible small refunds automatically (or escalate larger ones), and hand off unresolved issues to support staff—without breaking any Phase 1 staff copilot features.

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone number, without anyone being able to probe which customer IDs exist.
- As a customer, I want to ask policy/help questions and receive answers strictly from the help center with clear source citations, or an honest "not found" + ticket offer.
- As a customer, I want to check my own orders and tickets, and never accidentally or maliciously see another customer's data.
- As a customer, I want my conversation remembered within a chat session while keeping different chats and different customers completely isolated.
- As a support engineer, I want all customer interactions, logins, rate limits, and errors logged with customer IDs and zero leaked tokens or PII.

## 3. Rules

### Login & Session Security
- **A1 (Uniform Login Failure):** Customers authenticate with `customer_id` and the last 4 digits of their phone number. An unknown `customer_id` and wrong digits return the exact same 401 error (`"Wrong customer ID or digits."`).
- **A2 (Unguessable Session Token):** Successful login issues a cryptographically random session token required via `Authorization: Bearer <token>` on all protected endpoints. Logout invalidates the token immediately.
- **A3 (Server-Side Identity):** Customer identity is always resolved from the authenticated session on the server—never trusted from the user message or AI tool arguments.
- **G16 (Login Lockout):** After 5 failed login attempts for the same `customer_id` within 10 minutes, that `customer_id` is locked for 10 minutes (HTTP 429).

### Customer Assistant
- **A4 (8 Customer Tools):** The assistant has exactly 8 tools: `search_help`, `get_my_orders`, `get_order`, `find_products`, `check_refund`, `request_refund`, `create_ticket`, and `check_my_tickets`.
- **A5 (Grounded Behavior & Language):** Policy answers come only from `search_help` results with source citation (`"From: <Title>"`); on "not found", say so and offer a ticket without guessing. Order facts come only from tools. Reply in the customer's language (English, Urdu, or Roman Urdu). Discuss only QuickBasket and never other customers.
- **A6 (Isolated Conversation Memory):** Messages are remembered within the same `(customer_id, chat_id)` thread. Different chats and different customers share zero state.
- **A7 & G14 (Ownership Isolation):** Asking about another customer's order returns the exact same response as a non-existent order (`"No order found with ID X."`). Customers never see other customers' orders, tickets, or personal data.
- **G1–G7, G9, G13, G17 (Guardrails):** Phase 1 input/output/PII guardrails apply; model calls per run are capped at 8; `request_refund` calls per thread are capped at 2; help pages and order notes are treated strictly as data, never instructions.

### Backend API
- **A8 (Customer Endpoints):** Provide `GET /api/health`, `POST /api/login`, `POST /api/logout`, `POST /api/chat`, and `GET /api/tickets`, while preserving all Phase 1 endpoints.
- **A9 (Structured Chat Output):** Chat replies return `chat_id`, `reply`, `sources` (from `search_help` results used in that turn), and `ticket` (`{"ticket_id", "status"}` or `null`).
- **A10 (Auth & CORS):** Missing/invalid tokens return 401. Browser requests are restricted to the configured `FRONTEND_ORIGIN`.
- **A11 (Resilience):** Tool or help-center failures never crash the backend; the customer receives a polite apology and an offer of a ticket.
- **A12 (Audit Logging):** Follow Phase 1 JSONL logging (`time`, `level`, `event`, `thread_id`) plus `customer_id` on customer events (`login`, `rate_limited`, etc.). Never log session tokens or API keys.
- **G15 (Chat Rate Limit):** At most 20 chat messages per customer per 10 minutes (configurable); excess requests return HTTP 429 with a polite message.

## 4. Acceptance Criteria
1. `A1`–`A3`, `G16`: `load_customers` and `check_login` validate ID + last 4 phone digits; `/api/login` returns token + name, returns identical 401 for bad ID or bad digits, locks after 5 failures in 10 min (429), and `/api/logout` revokes the token.
2. `A4`–`A7`, `G14`: `CUSTOMER_TOOL_NAMES` has all 8 tools; every customer-scoped tool reads `runtime.context.customer_id` only; accessing another customer's order returns `"No order found with ID X."`.
3. `A6`: `chat_once` threads are keyed by `f"{customer_id}:{chat_id}"` so customers and chats never leak context across boundaries.
4. `A8`–`A11`, `G15`: `/api/health`, `/api/chat`, and `/api/tickets` enforce Bearer auth, per-customer rate limit (429), CORS, handover detection before agent run (when desk/handover is wired), and never crash on tool errors.
5. `A12`: Logs include `customer_id` and `login` / `rate_limited` events without logging tokens or unmasked PII.
6. Phase 1 regression: All existing Phase 1 tests and routes continue to pass.
7. At least 10 new offline tests pass using `ScriptedChatModel`/`FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, and FastAPI `TestClient`.
