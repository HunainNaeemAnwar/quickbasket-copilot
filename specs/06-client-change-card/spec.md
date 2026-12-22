# Spec: Client change card (Bonus)

- Feature: 06 Client change card
- Status: Done

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
After launching the core QuickBasket Support Copilot, the client requested two practical operational improvements that do not alter existing store, tool, or guardrail contracts:
1. Support staff need quick in-chat slash commands (`/tickets`, `/refunds`, `/help`) to inspect session tickets and refunds without leaving the chat or triggering an AI call.
2. Compliance and support leads need to filter audit logs by severity level (`WARNING`, `ERROR`, `INFO`) and event name (`guardrail_blocked`, `tool_call`, `approval`, etc.) directly from the CLI.

## 2. User stories
- As a support staff member, I want to type `/tickets` or `/refunds` inside the terminal chat so I can immediately verify what tickets or refunds were created in the current session without spending AI quota or restarting the chat.
- As a support staff member, I want `/help` inside the chat to remind me of all built-in chat commands (`new`, `exit`, `/tickets`, `/refunds`, `/help`).
- As a compliance reviewer, I want to filter the audit log by `--level` and/or `--event` (optionally with `--last N`) so I can inspect blocked messages, prompt leaks, or errors without reading unrelated `INFO` lines.

## 3. Rules

- **C1 (In-chat staff commands):**
  - Inside interactive chat, `/help`, `/tickets`, and `/refunds` (case-insensitive, trimmed) are handled locally before logging `message_in` or calling the AI model.
  - `/help` prints the list of available chat commands (`new`, `exit`, `/tickets`, `/refunds`, `/help`).
  - `/tickets` prints all tickets created in the current session's store (`ticket_id`, `priority`, `category`, `order_id`, `summary`), or a clear message when none exist.
  - `/refunds` prints all refunds issued in the current session's store (`refund_id`, `order_id`, `sku`, `reason`, `amount`), or a clear message when none exist.
  - None of these commands ever invoke the AI model, trigger guardrails, or log a customer `message_in` event.

- **C2 (Audit log filtering):**
  - A pure log-filtering function reads a JSONL log file and filters entries by optional `level` (case-insensitive), optional `event` (case-insensitive), and optional trailing `last` count.
  - A missing log file returns an empty list; `last <= 0` returns an empty list.
  - The `logs` CLI command supports `--level` and `--event` flags (standalone or combined with `--last`).
  - When `--last`, `--level`, or `--event` is provided, the CLI prints the matching formatted entries (or `"No matching log entries found."` when filters match nothing, `"Log file is empty."` when the file has no entries, or `"No log file found."` when the file does not exist).
  - When none of `--last`, `--level`, or `--event` are provided, `logs` continues to print the 8-counter summary (`L7`).

## 4. Acceptance Criteria
1. `C1`: Typing `/help`, `/tickets`, or `/refunds` in `run_chat` prints the expected output without calling the model or logging `message_in`.
2. `C1`: `/tickets` and `/refunds` show both empty-state messages and formatted records created in the session store.
3. `C2`: `filter_logs` filters accurately by `level`, `event`, combined `level` + `event`, and `last`, and returns `[]` on a missing file.
4. `C2`: `cli.main(["logs", "--level", ...])` and `cli.main(["logs", "--event", ...])` print matching entries in the standard readable format, and print `"No matching log entries found."` when nothing matches.
5. Existing `TECH-REQUIREMENTS.md` contracts (`TOOL_NAMES`, `Store` methods, `log_event`, `summarize_logs`) and all 89 existing tests remain 100% intact and passing.
