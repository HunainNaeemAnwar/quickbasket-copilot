# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (L1–L7): Write tests for `log_event` and `summarize_logs` | Files: `tests/test_logs.py` | Done when: log tests run and fail (`copilot/logs.py` not implemented yet)
- [ ] 2 (L1–L7): Implement `log_event` and `summarize_logs` in `copilot/logs.py` | Files: `copilot/logs.py` | Done when: Task 1 log tests pass
- [ ] 3 (R24–R26, R28–R29, L5): Write tests for `TOOL_NAMES`, `build_agent`, 5 tools, memory isolation, tool logging, and broken-tool recovery | Files: `tests/test_agent.py` | Done when: agent tests run and fail (`copilot/agent.py` not implemented yet)
- [ ] 4 (R24–R26, R28–R29, L5): Implement `copilot/agent.py` with LangChain 1.x `create_agent`, 5 tools, policy system prompt, `InMemorySaver`, and tool logging/error middleware | Files: `copilot/agent.py` | Done when: Task 3 agent tests pass
- [ ] 5 (R27, L8): Implement `copilot/cli.py` (`chat` with `new`/`exit` and tool progress, `logs`, `logs --last`) and add CLI smoke tests | Files: `copilot/cli.py`, `tests/test_logs.py`, `tests/test_agent.py` | Done when: CLI commands and all unit tests pass
- [ ] Last: run `uv run pytest`, verify zero real API calls and >= 8 new agent/logs tests, set `specs/02-agent-logs/spec.md` status to `Done` | Done when: all tests are green
