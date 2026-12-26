# Plan: Streaming Replies in Web Chat

- Feature: 16 Streaming replies in the web chat (Phase 2, Bonus)
- Spec: `specs/16-streaming-web-chat/spec.md`

## 1. Architecture & Touchpoints

1. **Agent Streaming Helper (`copilot/customer_agent.py`)**
   - Add `stream_chat_once(agent, customer_id, chat_id, message)` alongside `chat_once` (keeping `chat_once` intact).
   - Run `agent.stream({"messages": [HumanMessage(content=message)]}, config=config, context=CustomerContext(customer_id=customer_id), stream_mode=["messages", "updates"])`.
   - When `messages` yields `(msg_chunk, metadata)` from a model node with non-empty text (and not a tool message), emit `{"type": "token", "text": chunk_text}`.
   - When `updates` yields node outputs, extract fallback `AIMessage` text (in case middleware or a fake model short-circuits without `messages` chunks) and extract `sources` (`search_help`) and `ticket` (`create_ticket`, `request_refund`) from `ToolMessage` payloads.
   - If no `token` events were emitted during the run but a final `reply_text` exists, emit one `{"type": "token", "text": reply_text}` before `done`.
   - Finally emit `{"type": "done", "reply": reply_text, "sources": sources, "ticket": ticket}`.

2. **FastAPI SSE Endpoint (`copilot/api.py`)**
   - Keep `POST /api/chat` untouched.
   - Extract shared pre-check/handover helper if appropriate, or run the exact same auth (`_require_customer_session`), G15 rate-limit check (`429`), `message_in` logging, and `_detect_handover_if_available` escalation before returning `StreamingResponse(..., media_type="text/event-stream")`.
   - Format SSE frames as `event: <name>\ndata: <json>\n\n`.
   - Inside the generator:
     - Iterate `stream_chat_once(...)`, forwarding `token` events.
     - On `done`, merge `handover_ticket` if no tool ticket was created, append the `T9` ticket footer if missing (streaming the footer as an extra `token` event if needed so the live text matches `reply`), log `message_out`, and emit `event: done` with `{"chat_id", "reply", "sources", "ticket"}`.
     - On exception, log `error`, emit fallback apology `token` + `done` (or `event: error` + safe fallback), and never crash.

3. **Frontend SSE Client & Chat UI (`web/src/lib/api.ts`, `web/src/components/ChatWorkspace.tsx`)**
   - Add `streamChat(token, chatId, message, onToken)` in `web/src/lib/api.ts` using `fetch` + `response.body.getReader()` (`TextDecoder`) to parse SSE `event:` and `data:` lines.
   - Throw `ApiError(response.status, detail)` on non-OK HTTP responses (`401`, `429`, etc.).
   - Update `ChatWorkspace.tsx` `submitMessage` to append an empty assistant message immediately, update its `text` incrementally on each `onToken`, and finalize `text`, `sources`, and `ticket` when `streamChat` resolves. Remove the placeholder message if an error occurs before any tokens arrive.

## 2. Verification Strategy
- Offline unit and API tests in `tests/test_customer_agent.py` and `tests/test_api.py` using `ScriptedChatModel`, `fake_embeddings()`, `memory_qdrant()`, `TicketDesk(":memory:")`, and FastAPI `TestClient`.
- Run `uv run pytest -v` and `cd web && npm run lint && npm run build`.
