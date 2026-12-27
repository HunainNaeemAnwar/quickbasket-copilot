# Tasks: LangSmith Tracing

- **Feature:** 17 — LangSmith Tracing (Bonus)
- **Plan:** `specs/17-langsmith-tracing/plan.md`

> Each task takes 30 minutes or less. Write tests before code. Tick `[x]` only when the check passes.

- [x] **Task 1 (`LS1`–`LS6`): Write offline tests in `tests/test_tracing.py`**
  - Cover `is_tracing_enabled`, `tracing_summary` (no API key leak), `build_trace_config` (`thread_id` in `configurable` and `metadata`, `surface`, `tags`, `run_name`), `redact_trace_payload` (recursive `mask_pii`), `chat_once` / `stream_chat_once` trace metadata propagation, and `flush_traces` safe no-op.
  - Done when: `tests/test_tracing.py` is written and fails before implementation.

- [x] **Task 2 (`LS1`–`LS2`): Add LangSmith settings to `.env.example` and `copilot/config.py`**
  - Update `.env.example` with `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT`, `LANGSMITH_TRACING_SAMPLING_RATE`.
  - Add `is_tracing_enabled()`, `tracing_summary()`, and `python -m copilot.config tracing` in `copilot/config.py`.
  - Done when: config tests in `tests/test_tracing.py` pass offline.

- [x] **Task 3 (`LS3`–`LS6`): Implement `copilot/tracing.py` and integrate entrypoints**
  - Create `copilot/tracing.py` (`build_trace_config`, `redact_trace_payload`, `get_langsmith_client`, `flush_traces`).
  - Wire `build_trace_config` into `copilot/customer_agent.py`, `copilot/cli.py`, `copilot/api.py`, and `copilot/triage.py`.
  - Done when: `uv run pytest tests/test_tracing.py -v` passes offline.

- [x] **Task 4: Full regression check, docs, and finalize spec**
  - Update `README.md` with LangSmith tracing documentation and checklist item.
  - Run `uv run pytest -v`, tick all tasks, and mark `specs/17-langsmith-tracing/spec.md` Status as `Done`.
