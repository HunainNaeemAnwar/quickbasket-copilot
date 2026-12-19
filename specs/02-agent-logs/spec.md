# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Draft

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
QuickBasket support staff need an AI support copilot they can chat with in the terminal to look up orders, search products, check and issue refunds, and create support tickets. Every chat turn, tool call, and error must be recorded in a structured, privacy-safe log so staff can monitor activity, spot issues, and inspect summaries from the terminal without exposing personal data or API keys.

## 2. User stories
- As a support staff member, I want to chat with the copilot in the terminal, see which tools it is using while it works, and start a new chat or exit at any time, so that I can assist customers quickly.
- As a support staff member, I want the copilot to remember earlier messages in the current chat without mixing them with other chats, so that multi-turn conversations stay accurate.
- As a support staff member, I want the copilot to recover gracefully when a tool fails, apologise, and offer a ticket instead of crashing, so that support sessions never break mid-conversation.
- As a support lead, I want all chat events, tool calls, and errors written to a single JSON Lines log with personal data masked and message text truncated, so that I can audit activity and view summaries or recent log lines from the terminal.

## 3. Rules

### Agent & Chat (`R24`–`R29`)
- **R24:** The copilot has exactly 5 tools:
  - `get_order` — looks up an order (`R1`–`R4`)
  - `find_products` — searches products (`R6`)
  - `check_refund` — checks if an item can be refunded and how much (`R7`–`R13`)
  - `issue_refund` — pays a refund for one item line (`R14`)
  - `create_ticket` — creates a support ticket (`R15`–`R17`)
- **R25:** The copilot's instructions include the store policies (`data/policies.md`) and behavioral rules:
  - Use tools for every order fact and never invent one.
  - Check a refund before promising it.
  - Reply in the customer's language (English, Urdu, or Roman Urdu).
  - Talk only about QuickBasket.
  - Create a ticket when it cannot solve a problem.
- **R26:** The copilot remembers earlier messages in the same chat. Different chats share nothing. Staff can start a new chat at any time.
- **R27:** Staff chat with the copilot in the terminal. While it works, it shows which tools it is using. The reply appears only after the turn finishes (never streamed word-by-word, so Feature 3 safety checks can run before display). Typing `new` starts a new chat; `exit` ends.
- **R28:** If a tool breaks (raises an error), the copilot logs the error, apologises, offers a ticket, and the chat continues. It never crashes.
- **R29:** The AI model is chosen in settings (`config`) and passed in, never hardcoded or created inside the agent module. The API key is never in the code.

### Logging (`L1`–`L8`)
- **L1:** Everything goes into one log file, one line per event, in JSON Lines format (creating the folder if needed).
- **L2:** Every line has `time` (ISO format), `level` (`INFO`, `WARNING`, or `ERROR`), `event`, and `thread_id` (when there is a chat).
- **L3:** Supported events and levels:
  - `message_in` (`INFO`) — customer message arrives (`text`, `chars`)
  - `message_out` (`INFO`) — copilot replies (`text`)
  - `tool_call` (`INFO`) — a tool runs (`tool`, `args`, `ok`, `ms`)
  - `approval` (`INFO`) — staff approve or reject a refund (`tool`, `decision`, `reason`)
  - `guardrail_blocked` (`WARNING`) — customer message blocked (`rule`, `text`)
  - `prompt_leak_blocked` (`WARNING`) — reply blocked (`G6`)
  - `chat_flagged` (`WARNING`) — chat flagged after 3 blocks (`ticket_id`)
  - `error` (`ERROR`) — something breaks (`where`, `error`)
- **L4:** Personal data is hidden (`[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`) in every log field, including inside nested dicts and lists. The API key is never logged. Message text (`message_in` / `message_out`) is truncated to at most 500 characters; blocked text (`guardrail_blocked`) is truncated to at most 200 characters.
- **L5:** For each tool call, the log records `tool`, `args` (masked), `ok` (`true`/`false`), and `ms` (milliseconds).
- **L6:** Staff decisions (`approval`) record `tool`, `decision` (`approve`, `reject`, or `auto`), and `reason` (logged in full when Feature 3 adds approval; supported by the logger and summary now).
- **L7:** A log summary counts: `messages_in`, `messages_out`, `tool_calls`, `tool_errors` (tool calls with `ok` false), `blocked` (`guardrail_blocked` + `prompt_leak_blocked`), `refunds_approved` (`approval` of `issue_refund` with `decision` `approve` or `auto`), `refunds_rejected`, and `errors` (lines with level `ERROR`). A missing log file returns all zeros.
- **L8:** Staff can view the summary and the last N (default 20) log lines in an easy-to-read form from the terminal.

## 4. Acceptance Criteria
- **L1-a:** Writing a log event creates parent directories if missing, appends one valid JSON object per line, and returns the logged dict.
- **L2-a:** Every logged line includes `time` (ISO), `level`, `event`, and `thread_id` when provided.
- **L4-a:** PII inside top-level strings, nested dicts, and lists is masked; `message_in`/`message_out` `text` is truncated to 500 chars; `guardrail_blocked` `text` is truncated to 200 chars.
- **L7-a:** `summarize_logs` returns all 8 exact keys with `0` on a missing file, and accurately counts each event type including `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, and `errors`.
- **R24-a:** `TOOL_NAMES` matches the exact 5 tools and `build_agent` exposes all 5 tools with clear docstrings and correct inputs/outputs wrapping `Store`.
- **R25-a:** The agent system prompt includes `data/policies.md` and the behavioral instructions (use tools for facts, check refund before promising, reply in customer's language, QuickBasket-only, create ticket when stuck).
- **R26-a:** Using the same `thread_id` preserves conversation history across turns; using a different `thread_id` isolates conversations. Two agents with separate stores/checkpointers share no state.
- **R28-a, L5-a:** A raising tool does not crash the agent; it logs `tool_call` (`ok=False`) and `error` (`level="ERROR"`), and returns a safe error message so the agent can apologise and offer a ticket.
- **L5-b:** A successful tool call logs `tool_call` with `tool`, masked `args`, `ok=True`, and `ms >= 0`.
- **R27-a, L8-a:** CLI `chat` supports `new` and `exit`, shows tool names during execution, prints the final reply, and logs `message_in`/`message_out`. CLI `logs` and `logs --last 20` print readable summaries and recent lines without crashing on a missing file.

## 5. Out of Scope
- Feature 3 guardrails (`G1`–`G9`: `check_input`, 3-strike flagging, `QB-SECRET-7731` prompt leak check, PII middleware, HITL `issue_refund` approval, model/tool call limits) and evals (`G11`–`G12`) — handled in Feature 3 (`03-guardrails-evals`).
- Ticket triage bonus (`R19`–`R23`) — handled after Features 1–3.
