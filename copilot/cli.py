"""Terminal CLI for QuickBasket Support Copilot (`chat` and `logs`)."""

import argparse
import json
import sys
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage

from copilot.agent import build_agent
from copilot.config import get_model
from copilot.logs import log_event, summarize_logs
from copilot.store import Store

DEFAULT_LOG_PATH = Path("logs/copilot.jsonl")


def _extract_reply_text(messages: Sequence[Any]) -> str:
    """Extract readable text from the final AIMessage in a state update."""
    for msg in reversed(messages):
        if isinstance(msg, AIMessage):
            content = msg.content
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                parts = [
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in content
                ]
                return "".join(parts)
            return str(content)
    return ""


def run_chat(
    agent: Any,
    log_path: str | Path = DEFAULT_LOG_PATH,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
) -> None:
    """Run the interactive terminal chat loop until the user types `exit`."""
    thread_id = uuid.uuid4().hex[:8]
    print_fn("QuickBasket Support Copilot. Type 'new' for a new chat, 'exit' to quit.")

    while True:
        try:
            user_text = input_fn("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print_fn("Goodbye!")
            break

        lower = user_text.lower()
        if lower == "exit":
            print_fn("Goodbye!")
            break
        if lower == "new":
            thread_id = uuid.uuid4().hex[:8]
            print_fn(f"Started a new chat ({thread_id}).")
            continue

        log_event(
            log_path,
            "message_in",
            thread_id=thread_id,
            text=user_text,
            chars=len(user_text),
        )

        reply_text = ""
        try:
            for chunk in agent.stream(
                {"messages": [HumanMessage(content=user_text)]},
                config={"configurable": {"thread_id": thread_id}},
                stream_mode="updates",
            ):
                if not isinstance(chunk, dict):
                    continue
                for node_output in chunk.values():
                    if not isinstance(node_output, dict):
                        continue
                    messages = node_output.get("messages") or []
                    for msg in messages:
                        tool_calls = getattr(msg, "tool_calls", None) or []
                        for tc in tool_calls:
                            name = tc.get("name") if isinstance(tc, dict) else getattr(tc, "name", "")
                            if name:
                                print_fn(f"  [tool] {name}")
                    candidate = _extract_reply_text(messages)
                    if candidate:
                        reply_text = candidate
        except Exception as exc:
            log_event(
                log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where="cli.chat",
                error=str(exc),
            )
            reply_text = "Sorry, something went wrong. Please try again or start a new chat."

        log_event(log_path, "message_out", thread_id=thread_id, text=reply_text)
        print_fn(f"Copilot: {reply_text}")


def format_log_summary(summary: dict[str, int]) -> str:
    """Format the 8 log summary counters in an easy-to-read block."""
    lines = [
        "Log Summary:",
        f"  Messages in:      {summary['messages_in']}",
        f"  Messages out:     {summary['messages_out']}",
        f"  Tool calls:       {summary['tool_calls']}",
        f"  Tool errors:      {summary['tool_errors']}",
        f"  Blocked:          {summary['blocked']}",
        f"  Refunds approved: {summary['refunds_approved']}",
        f"  Refunds rejected: {summary['refunds_rejected']}",
        f"  Errors:           {summary['errors']}",
    ]
    return "\n".join(lines)


def format_recent_logs(path: str | Path, last: int) -> str:
    """Format the last `last` lines of the JSONL log file for terminal reading."""
    target = Path(path)
    if not target.exists():
        return "No log file found."

    raw_lines = [line.strip() for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not raw_lines:
        return "Log file is empty."

    selected = raw_lines[-last:] if last > 0 else []
    formatted: list[str] = []
    for raw in selected:
        entry = json.loads(raw)
        ts = entry.get("time", "")
        level = entry.get("level", "")
        event = entry.get("event", "")
        thread_id = entry.get("thread_id", "-")
        extras = {
            k: v
            for k, v in entry.items()
            if k not in ("time", "level", "event", "thread_id")
        }
        detail = json.dumps(extras, ensure_ascii=False) if extras else ""
        formatted.append(f"[{ts}] {level:<7} {event} (chat={thread_id}) {detail}".rstrip())
    return "\n".join(formatted)


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="copilot.cli", description="QuickBasket Support Copilot CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    chat_parser = subparsers.add_parser("chat", help="Start interactive staff support chat")
    chat_parser.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    logs_parser = subparsers.add_parser("logs", help="View log summary or recent log lines")
    logs_parser.add_argument("--last", type=int, default=None, help="Show the last N log entries")
    logs_parser.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "chat":
        model = get_model()
        store = Store()
        agent = build_agent(model, store, log_path=args.log_path)
        run_chat(agent, log_path=args.log_path)
        return 0

    if args.command == "logs":
        if args.last is not None:
            print(format_recent_logs(args.log_path, args.last))
        else:
            print(format_log_summary(summarize_logs(args.log_path)))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
