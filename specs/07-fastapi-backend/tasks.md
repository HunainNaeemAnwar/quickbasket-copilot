# Tasks: FastAPI Backend (Bonus)

- Feature: 07 FastAPI backend
- Plan: `specs/07-fastapi-backend/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`B1`–`B6`): Write offline API tests in `tests/test_api.py`**
  - Files: `tests/test_api.py`
  - Cover `GET /health`, `GET /orders/{order_id}` (valid + 404), `GET /products`, `GET /tickets`, `GET /refunds`, `POST /chat` (normal, multi-turn, guardrail block), `POST /chat/approve` (approve & reject HITL), `POST /triage`, `GET /logs/summary`, and `GET /logs`.
  - Done when: `tests/test_api.py` is written and fails with `ModuleNotFoundError` before `copilot/api.py` exists.

- [x] **Task 2 (`B1`–`B6`): Implement `copilot/api.py`**
  - Files: `copilot/api.py`
  - Implement Pydantic schemas, `create_app`, lazy model/agent initialization, all routes, and module-level `app`.
  - Done when: `uv run pytest -v` passes all new and existing tests offline.

- [x] **Task 3 (`B1`–`B6`): Update docs and finalize spec status**
  - Files: `README.md`, `specs/07-fastapi-backend/spec.md`, `specs/07-fastapi-backend/tasks.md`
  - Update `README.md` (FastAPI bonus checkbox + run command), run `uv run pytest -v`, and set `specs/07-fastapi-backend/spec.md` Status to `Done`.
