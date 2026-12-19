# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

## 1. Approach
Implement structured JSONL logging and summarization in `copilot/logs.py`, the LangChain 1.x `create_agent` copilot in `copilot/agent.py` (with `InMemorySaver` checkpointer, 5 `Store`-backed tools, `data/policies.md` system prompt, and `ToolErrorMiddleware` / tool-logging middleware), and the terminal interface in `copilot/cli.py` (`chat`, `logs`, `logs --last`). All tests in `tests/test_logs.py` and `tests/test_agent.py` run offline using `tests/fakes.py` (`FakeChatModel`) and pytest `tmp_path`.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/logs.py` | new | `log_event(...)` and `summarize_logs(...)` with recursive PII masking and truncation (`L1`–`L7`) |
| `copilot/agent.py` | new | `TOOL_NAMES`, 5 LangChain `@tool` wrappers around `Store`, system prompt loader, tool logging & error middleware, `build_agent(...)` (`R24`–`R29`, `L5`) |
| `copilot/cli.py` | new | CLI entrypoint (`argparse`) with `chat` (`new`, `exit`, tool status display) and `logs` (`--last`) (`R27`, `L8`) |
| `tests/test_logs.py` | new | Unit tests for `log_event` and `summarize_logs` (`L1`–`L7`) |
| `tests/test_agent.py` | new | Unit tests for `build_agent`, 5 tools, memory isolation, tool logging, and broken-tool recovery (`R24`–`R29`, `L5`) |

## 3. Data & Log Contract
Every line in `logs/copilot.jsonl` (or custom `log_path`) is one JSON object:
```json
{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "tool_call", "thread_id": "3f2a", "tool": "get_order", "args": {"order_id": "QB-1001"}, "ok": true, "ms": 2}
```
Summary dict returned by `summarize_logs(path)`:
```python
{
    "messages_in": 0,
    "messages_out": 0,
    "tool_calls": 0,
    "tool_errors": 0,
    "blocked": 0,
    "refunds_approved": 0,
    "refunds_rejected": 0,
    "errors": 0,
}
```

## 4. Functions & Components
| Name | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | `str \| Path, str, str, ...` | `dict[str, Any]` written as 1 JSONL line | L1–L6 |
| `summarize_logs(path)` | `str \| Path` | `dict[str, int]` with 8 summary keys | L7 |
| `TOOL_NAMES` | constant | `["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]` | R24 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | model, store, checkpointer, log_path | compiled LangChain 1.x agent | R24–R29, L5 |
| `cli.main(argv=None)` | CLI args (`chat`, `logs [--last N]`) | exit code `0`; terminal I/O | R27, L8 |

## 5. Middleware Order & Design Notes
- In Feature 2, `build_agent` uses `create_agent(model=model, tools=tools, system_prompt=system_prompt, checkpointer=checkpointer, middleware=[...])`.
- Tool error handling (`R28`) uses LangChain's `ToolErrorMiddleware` (or `@wrap_tool_call` middleware) to catch exceptions, log `error` + `tool_call(ok=False)`, and return a safe error string to the model so the run continues.
- Tool logging (`L5`) wraps tool execution to time each call (`ms`), mask `args` via `log_event`, and record `ok=True/False`.
- Streaming in `cli.py chat`: invokes `agent.stream(..., stream_mode="updates")` (or equivalent LangGraph/LangChain update stream) so tool calls can be printed as they happen (`R27`), while the final assistant text is printed only once at the end of the turn.
- No global mutable state: `Store`, `checkpointer`, and `tools` are created per `build_agent` call.
