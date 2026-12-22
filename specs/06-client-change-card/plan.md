# Plan: Client change card (Bonus)

- Feature: 06 Client change card
- Based on: `specs/06-client-change-card/spec.md`, `TECH-REQUIREMENTS.md` (Sections 4, 6, 8)

## 1. Architecture & File Changes

1. **`copilot/logs.py`** (extend existing module):
   - Add `filter_logs(path: str | Path, level: str | None = None, event: str | None = None, last: int | None = None) -> list[dict[str, Any]]`:
     - If `path` does not exist, return `[]`.
     - Read non-empty JSONL lines, parse each JSON dict.
     - Filter by `level` (case-insensitive) when provided and `event` (case-insensitive) when provided.
     - If `last is not None`, return `entries[-last:]` when `last > 0`, else `[]`.
   - Keep `log_event` and `summarize_logs` completely unchanged.

2. **`copilot/cli.py`** (extend existing CLI):
   - Import `filter_logs` from `copilot.logs`.
   - Update `run_chat(agent, log_path=DEFAULT_LOG_PATH, input_fn=input, print_fn=print, store: Store | None = None)`:
     - Pass `store=store` from `main()` when running `chat`.
     - Handle `/help`, `/tickets`, `/refunds` before `log_event(..., "message_in", ...)` and `agent.stream(...)`:
       - `/help` prints available commands (`new`, `exit`, `/tickets`, `/refunds`, `/help`).
       - `/tickets` prints formatted tickets from `store.list_tickets()` (or `"No tickets created in this session."` / unavailable message if `store is None`).
       - `/refunds` prints formatted refunds from `store.list_refunds()` (or `"No refunds issued in this session."` / unavailable message if `store is None`).
   - Update `format_recent_logs(path: str | Path, last: int | None = None, level: str | None = None, event: str | None = None) -> str`:
     - Preserve `"No log file found."` and `"Log file is empty."` behavior.
     - Use `filter_logs(path, level=level, event=event, last=last)`.
     - If filtered result is empty (with active filters or `last == 0`), return `"No matching log entries found."`.
   - Update `build_parser()` for `logs`:
     - Add `--level` (`default=None`) and `--event` (`default=None`).
   - Update `main()` for `logs`:
     - Run `format_recent_logs(args.log_path, last=args.last, level=args.level, event=args.event)` whenever any of `args.last`, `args.level`, or `args.event` is not `None`; otherwise print `format_log_summary(summarize_logs(args.log_path))`.

3. **`tests/test_logs.py` & `tests/test_agent.py`** (offline tests):
   - `tests/test_logs.py`: Add `test_C2a_filter_logs_by_level_event_and_last` and `test_C2b_cli_logs_filters_by_level_and_event`.
   - `tests/test_agent.py`: Add `test_C1a_cli_chat_slash_commands_inspect_store_without_calling_model`.

## 2. Verification Plan
- `uv run pytest -v`: All 89 existing tests + 3 new tests pass offline with zero real API calls.
- Manual CLI check: `uv run python -m copilot.cli logs --level WARNING --last 5`.
