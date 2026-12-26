# Tasks: Streaming Replies in Web Chat

- Feature: 16 Streaming replies in the web chat (Phase 2, Bonus)
- Plan: `specs/16-streaming-web-chat/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] **Task 1 (`SR1`–`SR4`): Write offline tests for `stream_chat_once` and `POST /api/chat/stream`**
  - Files: `tests/test_customer_agent.py`, `tests/test_api.py`
  - Cover `stream_chat_once` token + `done` events (with `sources` and `ticket`), `POST /api/chat/stream` SSE response, handover ticket footer, `401` unauthorized, `429` rate limit, and `POST /api/chat` non-regression.
  - Done when: new tests are written and fail before the streaming implementation.

- [x] **Task 2 (`SR1`–`SR4`): Implement `stream_chat_once` and `POST /api/chat/stream`**
  - Files: `copilot/customer_agent.py`, `copilot/api.py`
  - Implement `stream_chat_once` and the `POST /api/chat/stream` SSE endpoint with auth, rate limit, handover, ticket footer, error handling, and logging.
  - Done when: `uv run pytest tests/test_customer_agent.py tests/test_api.py -v` passes offline.

- [x] **Task 3 (`SR5`): Implement `streamChat` and live token rendering in the web chat**
  - Files: `web/src/lib/api.ts`, `web/src/components/ChatWorkspace.tsx`
  - Implement SSE parsing in `streamChat` and live assistant message updates in `ChatWorkspace.tsx` while keeping `"typing…"`, `sources`, `ticket`, `401` logout, and `429` error handling working.
  - Done when: `cd web && npm run lint && npm run build` passes cleanly.

- [x] **Task 4: Full regression check & finalize spec**
  - Files: `specs/16-streaming-web-chat/spec.md`, `specs/16-streaming-web-chat/tasks.md`
  - Run `uv run pytest -v` and `cd web && npm run lint && npm run build`, tick all tasks, and mark `specs/16-streaming-web-chat/spec.md` Status as `Done`.
