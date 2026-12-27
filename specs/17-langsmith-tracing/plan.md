# Plan: LangSmith Tracing

- **Feature:** 17 — LangSmith Tracing (Bonus)
- **Spec:** `specs/17-langsmith-tracing/spec.md`

---

## 1. Architecture & Design

1. **No Duplicate Instrumentation:**
   - LangChain 1.x (`create_agent`) and LangGraph automatically emit traces to LangSmith when `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` are configured.
   - We do not wrap agent calls in extra `@traceable` decorators. Instead, we enrich every invocation's `RunnableConfig` via a single helper `build_trace_config(...)`.

2. **Decoupled Tracing Module (`copilot/tracing.py`):**
   - Pure helper module with no global mutable state and no model creation.
   - Reuses `mask_pii()` from `copilot/safety.py` for recursive PII redaction (`redact_trace_payload`).
   - Uses `langchain_core.tracers.langchain.wait_for_all_tracers()` inside `flush_traces()` (wrapped in a safe guard so disabled tracing or missing tracer never raises).

3. **Config Helpers (`copilot/config.py` & `.env.example`):**
   - Add `is_tracing_enabled()` and `tracing_summary()` reading `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT`, and `LANGSMITH_TRACING_SAMPLING_RATE`.
   - Extend `python -m copilot.config` CLI dispatch to support `tracing` subcommand.

4. **Entrypoints Updated:**
   - `copilot/customer_agent.py` (`chat_once`, `stream_chat_once`)
   - `copilot/cli.py` (`chat`, `triage`)
   - `copilot/api.py` (`/chat`, `/chat/approve`)
   - `copilot/triage.py` (`triage_message`)

---

## 2. Verification Strategy

- **Offline Unit & Integration Tests (`tests/test_tracing.py`):**
  - Test `LS1`–`LS6` with `monkeypatch` and `ScriptedChatModel` / `FakeChatModel` — zero network calls and zero `.env` dependency.
- **Full Regression:**
  - Run `uv run pytest -v` to confirm all existing 180+ tests and new tracing tests pass.
