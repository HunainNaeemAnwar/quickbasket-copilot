# Plan: FastAPI Backend (Bonus)

- Feature: 07 FastAPI backend
- Based on: `specs/07-fastapi-backend/spec.md`, `TECH-REQUIREMENTS.md` (Sections 4, 6, 8)

## 1. Architecture & File Changes

1. **`copilot/api.py`** (new module):
   - Define Pydantic request/response schemas:
     - `ChatRequest(message: str, thread_id: str | None = None)`
     - `ApprovalDecision(decision: Literal["approve", "reject"], reason: str | None = None)`
     - `ApproveRequest(thread_id: str, decisions: list[ApprovalDecision])`
     - `PendingApproval(tool: str, args: dict[str, Any])`
     - `ChatResponse(status: Literal["ok", "approval_required"], thread_id: str, reply: str, tools_used: list[str], pending_approvals: list[PendingApproval])`
     - `TriageRequest(message: str)`
   - Define helper `_extract_reply_text` and `_run_agent_stream(agent, payload, config)` (reusing the same `agent.stream(..., stream_mode="updates")` pattern as `copilot/cli.py` to collect `tools_used`, `reply`, and `__interrupt__` items without streaming partial unsafe output).
   - Define `create_app(model: BaseChatModel | None = None, store: Store | None = None, log_path: str | Path = "logs/copilot.jsonl") -> FastAPI`:
     - Store `store` (default `Store()`), `log_path` (`Path(log_path)`), `model` (optional), and `agent` (`None` until needed) on `app.state`.
     - Lazy-resolve `model` via `get_model()` and `agent` via `build_agent(model, store, log_path=log_path)` only when an AI endpoint (`/chat`, `/chat/approve`, `/triage`) is called and no injected model/agent exists. This guarantees `import copilot.api` and non-AI endpoints work without `.env`.
   - Register routes:
     - `GET /health` -> `{"status": "ok", "today": store.today}`
     - `GET /orders/{order_id}` -> `store.get_order(order_id)` or `HTTPException(404, "Order not found")`
     - `GET /products` (`q: str = ""`) -> `{"products": store.find_products(q)}`
     - `GET /tickets` -> `{"tickets": store.list_tickets()}`
     - `GET /refunds` -> `{"refunds": store.list_refunds()}`
     - `POST /chat` -> logs `message_in`, streams agent, returns `ChatResponse` (logs `message_out` when `status == "ok"` and `reply` is non-empty).
     - `POST /chat/approve` -> validates non-empty `decisions`, logs each `approval` (`L6`), resumes via `Command(resume={"decisions": ...})`, returns `ChatResponse` (logs `message_out` when complete).
     - `POST /triage` -> calls `triage_message(req.message, model)` and returns `TicketTriage`.
     - `GET /logs/summary` -> `summarize_logs(log_path)`
     - `GET /logs` (`level: str | None = None`, `event: str | None = None`, `last: int | None = None`) -> `{"entries": filter_logs(log_path, level=level, event=event, last=last)}`
   - Expose module-level `app = create_app()` for `uv run uvicorn copilot.api:app --reload`.

2. **`tests/test_api.py`** (new offline test suite):
   - Use `fastapi.testclient.TestClient` with `create_app(model=FakeChatModel(...), store=Store(today="2026-12-21"), log_path=tmp_path / "api.jsonl")`.
   - Cover `B1`–`B6`: health/orders/products/tickets/refunds, chat normal + multi-turn + blocked jailbreak + PII masking, HITL `approval_required` -> `approve` and `reject` flows, triage with safety escalation, and logs summary + filtered logs.

3. **`README.md`**:
   - Tick `[x] Bonus: backend (FastAPI)` and add the `uvicorn copilot.api:app --reload` run command.

## 2. Verification Plan
- `uv run pytest -v`: All existing 92 tests + new API tests pass offline with zero real API calls.
