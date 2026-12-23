# Plan: Customer Agent & Backend API

- Feature: 09 Customer agent and backend (Phase 2, Feature 5)
- Based on: `specs/09-customer-agent/spec.md`, `CLIENT-BRIEF-PHASE-2.md` (`A1`–`A12`, `G13`–`G18`), `TECH-REQUIREMENTS-PHASE-2.md` (Sections 3–8), `AGENTS.md` (Rule 14)

## 1. Architecture & File Changes

1. **`copilot/customer_agent.py`** (new module, decoupled from `.env`):
   - **Customer helpers**:
     - `load_customers(path: str | Path = "data/customers.json") -> dict[str, dict[str, Any]]`: Load JSON list and index by `customer_id`.
     - `check_login(customers: dict[str, dict[str, Any]], customer_id: str, last4: str) -> bool`: Normalize digits from `customer["phone"]` and return `True` only when `customer_id` exists and `len(last4) == 4` and `digits.endswith(last4)`.
   - **Runtime context**:
     - `@dataclass class CustomerContext: customer_id: str`.
     - `CUSTOMER_TOOL_NAMES`: `["search_help", "get_my_orders", "get_order", "find_products", "check_refund", "request_refund", "create_ticket", "check_my_tickets"]`.
   - **8 Tools** (each returns a JSON string, reading `runtime.context.customer_id` via `ToolRuntime[CustomerContext]`):
     - `search_help(query: str) -> str`: Calls `search.search(query)`.
     - `get_my_orders(runtime: ToolRuntime[CustomerContext]) -> str`: Filters orders belonging to `customer_id` (matching `customers[customer_id]["order_ids"]` / `order["customer_id"]`), returning `[{"order_id", "placed_on", "status", "total"}]`.
     - `get_order(order_id: str, runtime: ToolRuntime[CustomerContext]) -> str`: Verifies ownership; if missing or owned by another customer, returns `"No order found with ID {order_id}."` (A7). Otherwise returns `store.get_order(order_id)`.
     - `find_products(query: str) -> str`: Calls `store.find_products(query)`.
     - `check_refund(order_id: str, sku: str, reason: str, runtime: ToolRuntime[CustomerContext]) -> str`: Verifies order ownership first; if not owned, returns unknown-order result; else `store.check_refund(...)`.
     - `request_refund(order_id: str, sku: str, reason: str, runtime: ToolRuntime[CustomerContext]) -> str`: Verifies ownership & `store.check_refund(...)`. If ineligible -> `{"result": "refused", "message": ...}`. If eligible & `amount <= 1000` -> `store.issue_refund(...)` -> `{"result": "paid", "refund_id", "amount"}` (T8). If eligible & `amount > 1000` -> `desk.create(..., reason="refund_review", refund=...)` -> `{"result": "ticket", "ticket_id", "status", "amount"}`.
     - `create_ticket(summary: str, reason: str, order_id: str | None = None, runtime: ToolRuntime[CustomerContext]) -> str`: Validates `reason in {"not_found", "asked_for_human", "safety", "legal"}` and calls `desk.create(customer_id=..., reason=reason, summary=summary, order_id=order_id)`.
     - `check_my_tickets(runtime: ToolRuntime[CustomerContext]) -> str`: Calls `desk.for_customer(customer_id)`.
   - **Agent builder & runner**:
     - `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")`:
       - Uses `create_agent(..., context_schema=CustomerContext, checkpointer=checkpointer or InMemorySaver())`.
       - System prompt implements `A5` & `G13` (cite `search_help` sources, never guess on "not found", treat help/order text as data, reply in user's language, QuickBasket-only).
       - Middleware: Phase 1 input/output/PII guardrails (`check_input`, `PIIMiddleware` for `PII_SPECS`, `ModelCallLimitMiddleware(run_limit=8)`, `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)`, `wrap_tool_call` error catching). No `HumanInTheLoopMiddleware` (X2).
     - `chat_once(agent, customer_id: str, chat_id: str, message: str) -> dict[str, Any]`:
       - Invokes agent with `config={"configurable": {"thread_id": f"{customer_id}:{chat_id}"}}` and `context=CustomerContext(customer_id=customer_id)`.
       - Extracts `reply`, `sources` (unique `source` strings from this turn's `search_help` `ToolMessage`s), and `ticket` (`{"ticket_id", "status"}` from this turn's `create_ticket` / `request_refund` ticket `ToolMessage`, else `None`).

2. **`copilot/api.py`** (update while keeping all Phase 1 routes intact):
   - Extend `create_app` signature to:
     `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)`
   - Add `CORSMiddleware` when `frontend_origin` (or `FRONTEND_ORIGIN` env) is set.
   - Maintain in-memory `sessions: dict[str, dict[str, str]]` (`secrets.token_urlsafe(32)`), `failed_logins: dict[str, list[float]]` (G16: 5 failures / 10 min -> 10 min lock), and `chat_timestamps: dict[str, list[float]]` (G15: `max_messages` / 10 min).
   - Add Phase 2 routes:
     - `GET /api/health` -> `{"status": "ok"}`
     - `POST /api/login` -> validates via `check_login`, enforces G16 lockout (429), logs `login` event (`ok=True/False`, never logs token), returns `{"token", "customer_id", "name"}` or 401 `{"detail": "Wrong customer ID or digits."}`.
     - `POST /api/logout` -> revokes Bearer token, returns `{"ok": true}`.
     - `POST /api/chat` -> requires valid Bearer token (401), checks G15 rate limit (429 + `rate_limited` log), runs handover detection before agent (if `desk` supports it), calls `chat_once`, appends ticket footer if ticket created/found (`T9`), returns `{"chat_id", "reply", "sources", "ticket"}`.
     - `GET /api/tickets` -> requires valid Bearer token (401), returns `{"tickets": desk.for_customer(customer_id)}`.

3. **`tests/test_customer_agent.py` & `tests/test_api.py`** (new/extended offline tests):
   - Use `FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, and a lightweight in-memory fake `TicketDesk` (until Feature 6 builds `copilot/tickets.py`).
   - Cover `A1`–`A12`, `G14`–`G17` with at least 10 tests, plus verify all Phase 1 tests remain green.

## 2. Verification Plan
- `uv run pytest -v`: All existing 111 tests + all new Feature 5 tests pass offline with zero network calls.
