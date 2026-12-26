# Spec: Streaming Replies in Web Chat

- Feature: 16 Streaming replies in the web chat (Phase 2, Bonus)
- Status: Draft

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Stream assistant replies token-by-token into the customer web chat so customers see the answer appear live instead of waiting for the entire response to finish, while preserving every Phase 2 security, rate-limiting, handover, and contract rule.

## 2. User stories
- As a customer, I want to see the assistant's reply appear word-by-word in real time while it is being generated, so the chat feels fast and responsive.
- As a customer, I still want sources and any created ticket badge (with the 24-hour reply note) to appear cleanly when the reply finishes.
- As a lead, I want the existing non-streaming JSON chat endpoint to remain unchanged so all Phase 2 contracts and automated evaluations continue to pass without regression.
- As a security-conscious lead, I want the streaming endpoint to enforce the exact same login token check, 10-minute message rate limit, PII masking, handover escalation, and crash-free error handling.

## 3. Rules

- **SR1 (Non-Breaking Contract):** The existing JSON chat endpoint continues to work identically and returns the full response object. Streaming is exposed as a dedicated streaming endpoint.
- **SR2 (Auth & Rate Limit Before Streaming):** Requests to the streaming endpoint must validate the customer session token (`401` if missing/invalid) and enforce the per-customer 10-minute message limit (`429` if exceeded) before opening the event stream.
- **SR3 (Live Token Events & Final Metadata):** While the assistant generates its answer, the backend streams incremental text chunks (`token` events) followed by a final completion event (`done`) containing `chat_id`, the full `reply`, `sources`, and `ticket` (if any).
- **SR4 (Handover, Ticket Footer & Logging):** Pre-agent handover detection (`safety`, `legal`, `asked_for_human`), automatic ticket footer appending, and `message_in` / `escalated` / `message_out` logging apply identically to streamed turns. If an error occurs during streaming, a safe apology is streamed and logged without crashing.
- **SR5 (Live Web Chat Rendering):** The customer web chat sends messages via the streaming endpoint, renders incoming tokens into the assistant bubble in real time, keeps the Send button disabled with a `"typing…"` indicator until completion, and attaches `sources` and `ticket` once `done` arrives. `401` logs the customer out; `429` and network errors show clear messages.

## 4. Acceptance Criteria
1. **SR1:** Existing `POST /api/chat` tests and Phase 2 contracts continue to pass unchanged.
2. **SR2:** Unauthenticated requests to the streaming endpoint return `401`, and exceeding the rate limit returns `429`.
3. **SR3–SR4:** Streaming responses emit `token` events and a final `done` event with `chat_id`, `reply`, `sources`, and `ticket` (including the 24-hour footer when a ticket exists), and log `message_in` / `message_out` with PII masked.
4. **SR5:** The web chat displays streamed tokens live and passes `npm run lint` and `npm run build` with zero secrets in frontend files.
