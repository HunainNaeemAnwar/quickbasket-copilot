# Spec: LangSmith Tracing

- **Feature:** 17 — LangSmith Tracing (Bonus)
- **Status:** Draft
- **Applies to:** Phase 1 Staff Copilot (`cli.py`, `api.py`, `triage.py`) & Phase 2 Customer Assistant (`customer_agent.py`, `api.py`)

---

## 1. Goal

Enable privacy-safe, thread-grouped observability in LangSmith for all QuickBasket LangChain/LangGraph runs when configured via `.env`, with zero impact when tracing is disabled and zero network dependency in offline tests.

---

## 2. Requirements

- **LS1 (Opt-in Configuration):**
  - Tracing is controlled by environment variables in `.env` (documented in `.env.example`):
    - `LANGSMITH_TRACING` (`true` to enable; disabled by default)
    - `LANGSMITH_API_KEY` (secret; never logged, printed, or exposed in `web/` or API responses)
    - `LANGSMITH_PROJECT` (default `quickbasket-copilot`)
    - `LANGSMITH_ENDPOINT` (default `https://api.smith.langchain.com`)
    - `LANGSMITH_TRACING_SAMPLING_RATE` (default `1.0`)
  - When `LANGSMITH_TRACING` is not `true` or `LANGSMITH_API_KEY` is missing, tracing stays disabled and all commands/tests run normally without error.

- **LS2 (Safe Status Check):**
  - `copilot/config.py` exposes `is_tracing_enabled()` and `tracing_summary()`.
  - `tracing_summary()` returns `{"enabled": bool, "project": str, "endpoint": str, "sampling_rate": float}` and **never** includes `LANGSMITH_API_KEY`.
  - `uv run python -m copilot.config tracing` prints the safe tracing status without printing any secret.

- **LS3 (Thread Grouping & Metadata):**
  - `copilot/tracing.py` exposes `build_trace_config(...)` returning a LangGraph/LangChain `RunnableConfig` dict with:
    - `configurable.thread_id`
    - `metadata.thread_id` (same ID so LangSmith groups multi-turn conversations and child runs into Threads)
    - `metadata.surface` (`staff_cli`, `staff_api`, `customer_web`, `triage`, or `eval`)
    - `metadata.app` (`quickbasket-copilot`)
    - Optional non-PII `metadata.customer_id` / `metadata.chat_id`
    - `tags`: `["quickbasket", surface, ...]`
    - `run_name`: descriptive root run name
  - LangChain/LangGraph's native automatic tracing is used (no duplicate `@traceable` wrappers around `create_agent`).

- **LS4 (PII & Secret Protection):**
  - `metadata` and `tags` must never contain raw customer messages, phone numbers, CNICs, emails, card numbers, or API keys.
  - `copilot/tracing.py` provides `redact_trace_payload(value)` using `mask_pii()` recursively on strings, lists, and dicts, plus `get_langsmith_client()` configured with PII-safe redaction (`hide_inputs`/`anonymizer` support) when `langsmith` is available.

- **LS5 (Entrypoint Integration):**
  - `copilot/customer_agent.py`: `chat_once` and `stream_chat_once` attach `build_trace_config` with `surface="customer_web"`, `customer_id`, `chat_id`, `run_name="customer_chat"`.
  - `copilot/cli.py`: staff `chat` attaches `surface="staff_cli"`, `run_name="staff_chat"`; `triage` flushes traces before exiting.
  - `copilot/api.py`: staff `/chat` and `/chat/approve` attach `surface="staff_api"`.
  - `copilot/triage.py`: `triage_message` accepts optional `config` / attaches `surface="triage"`, `run_name="ticket_triage"`.

- **LS6 (Flush for Short-Lived Runs & Offline Tests):**
  - `copilot/tracing.py` provides `flush_traces()` which flushes pending LangSmith tracers when tracing is enabled and safely no-ops when disabled.
  - All tests in `tests/test_tracing.py` run 100% offline without `.env` or network calls.
