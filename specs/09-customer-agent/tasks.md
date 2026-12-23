# Tasks: Customer Agent & Backend API

- Feature: 09 Customer agent and backend (Phase 2, Feature 5)
- Plan: `specs/09-customer-agent/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`A1`–`A7`, `G14`, `G17`): Write offline tests for `copilot/customer_agent.py` in `tests/test_customer_agent.py`**
  - Files: `tests/test_customer_agent.py`
  - Cover `load_customers`, `check_login`, 8-tool list (`CUSTOMER_TOOL_NAMES`), `get_my_orders`, `get_order` ownership isolation (`A7`), `request_refund` (refused / `<=1000` paid / `>1000` ticket), `chat_once` thread isolation (`customer_id:chat_id`), `sources` & `ticket` extraction, and `G17` `request_refund` call limit (2).
  - Done when: `tests/test_customer_agent.py` is written and fails before `copilot/customer_agent.py` exists.

- [x] **Task 2 (`A1`–`A7`, `G13`, `G14`, `G17`): Implement `copilot/customer_agent.py`**
  - Files: `copilot/customer_agent.py`
  - Implement `load_customers`, `check_login`, `CustomerContext`, `CUSTOMER_TOOL_NAMES`, `build_customer_agent`, and `chat_once`.
  - Done when: `uv run pytest tests/test_customer_agent.py -v` passes offline.

- [x] **Task 3 (`A8`–`A12`, `G15`, `G16`): Write offline Phase 2 API tests in `tests/test_api.py`**
  - Files: `tests/test_api.py`
  - Cover `/api/health`, `/api/login` (success, same 401 for bad ID & bad digits, G16 429 lockout after 5 fails), `/api/logout`, `/api/chat` (401 without token, G15 429 rate limit, `sources`/`ticket` response), `/api/tickets`, and `login`/`rate_limited` logs without leaking tokens.
  - Done when: new tests in `tests/test_api.py` fail before `copilot/api.py` is updated.

- [x] **Task 4 (`A8`–`A12`, `G15`, `G16`): Update `copilot/api.py` with Phase 2 customer endpoints & finalize spec**
  - Files: `copilot/api.py`, `specs/09-customer-agent/spec.md`, `specs/09-customer-agent/tasks.md`
  - Extend `create_app` with Phase 2 parameters, CORS, token auth, rate limits, and `/api/*` routes while keeping all Phase 1 routes working.
  - Run `uv run pytest -v` (all Phase 1 + Phase 2 tests pass) and mark `spec.md` Status as `Done`.
