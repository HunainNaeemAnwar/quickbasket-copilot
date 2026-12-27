"""Terminal CLI for QuickBasket Support Copilot (`chat` and `logs`)."""

import argparse
import json
import os
import sys
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.knowledge import DEFAULT_COLLECTION, build_index
from copilot.logs import filter_logs, log_event, summarize_logs
from copilot.store import Store
from copilot.tickets import TicketDesk, approve_refund_ticket, reject_refund_ticket
from copilot.tracing import build_trace_config, flush_traces
from copilot.triage import triage_message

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


def _stream_turn(
    agent: Any,
    payload: Any,
    config: dict[str, Any],
    print_fn: Callable[[str], None],
) -> tuple[str, list[Any]]:
    """Stream one agent run/resume, printing tool names and returning (reply, interrupts)."""
    reply_text = ""
    interrupts: list[Any] = []

    for chunk in agent.stream(payload, config=config, stream_mode="updates"):
        if not isinstance(chunk, dict):
            continue
        if "__interrupt__" in chunk:
            raw_interrupts = chunk["__interrupt__"]
            if isinstance(raw_interrupts, (list, tuple)):
                interrupts.extend(raw_interrupts)
            elif raw_interrupts is not None:
                interrupts.append(raw_interrupts)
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

    return reply_text, interrupts


def _collect_hitl_decisions(
    interrupts: list[Any],
    thread_id: str,
    log_path: str | Path,
    input_fn: Callable[[str], str],
    print_fn: Callable[[str], None],
) -> list[dict[str, Any]]:
    """Prompt staff to approve or reject pending tool calls and log each decision (G8)."""
    decisions: list[dict[str, Any]] = []
    for intr in interrupts:
        value = getattr(intr, "value", intr)
        action_requests = value.get("action_requests", []) if isinstance(value, dict) else []
        for req in action_requests:
            tool_name = str(req.get("name", "issue_refund"))
            tool_args = req.get("args") or {}
            print_fn(
                f"  [approval required] {tool_name}: "
                f"{json.dumps(tool_args, ensure_ascii=False)}"
            )
            raw_choice = input_fn("Approve? (approve/reject): ").strip().lower()
            decision = "approve" if raw_choice in ("a", "approve", "yes", "y") else "reject"
            default_reason = "Approved by staff" if decision == "approve" else "Rejected by staff"
            reason = input_fn("Reason: ").strip() or default_reason
            log_event(
                log_path,
                "approval",
                thread_id=thread_id,
                tool=tool_name,
                decision=decision,
                reason=reason,
            )
            if decision == "approve":
                decisions.append({"type": "approve"})
            else:
                decisions.append({"type": "reject", "message": reason})
    return decisions


def _handle_chat_command(
    command: str,
    store: Store | None,
    print_fn: Callable[[str], None],
) -> bool:
    """Handle local in-chat slash commands without calling the AI model. Return True if handled."""
    if command == "/help":
        print_fn("Commands: new (fresh chat), exit (quit), /tickets, /refunds, /help")
        return True

    if command == "/tickets":
        if store is None:
            print_fn("Store inspection is unavailable in this chat session.")
            return True
        tickets = store.list_tickets()
        if not tickets:
            print_fn("No tickets created in this session.")
            return True
        for t in tickets:
            order_ref = t.get("order_id") or "-"
            print_fn(
                f"  {t['ticket_id']} | {t['priority']} | {t['category']} | "
                f"{order_ref} | {t['summary']}"
            )
        return True

    if command == "/refunds":
        if store is None:
            print_fn("Store inspection is unavailable in this chat session.")
            return True
        refunds = store.list_refunds()
        if not refunds:
            print_fn("No refunds issued in this session.")
            return True
        for r in refunds:
            print_fn(
                f"  {r['refund_id']} | {r['order_id']} | {r['sku']} | "
                f"{r['reason']} | Rs {r['amount']}"
            )
        return True

    return False


def run_chat(
    agent: Any,
    log_path: str | Path = DEFAULT_LOG_PATH,
    input_fn: Callable[[str], str] = input,
    print_fn: Callable[[str], None] = print,
    store: Store | None = None,
) -> None:
    """Run the interactive terminal chat loop until the user types `exit`."""
    thread_id = uuid.uuid4().hex[:8]
    print_fn("QuickBasket Support Copilot. Type 'new' for a new chat, 'exit' to quit, '/help' for commands.")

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
        if _handle_chat_command(lower, store, print_fn):
            continue

        log_event(
            log_path,
            "message_in",
            thread_id=thread_id,
            text=user_text,
            chars=len(user_text),
        )

        reply_text = ""
        config = build_trace_config(
            thread_id,
            surface="staff_cli",
            run_name="staff_chat",
        )
        try:
            reply_text, interrupts = _stream_turn(
                agent,
                {"messages": [HumanMessage(content=user_text)]},
                config,
                print_fn,
            )
            while interrupts:
                decisions = _collect_hitl_decisions(
                    interrupts,
                    thread_id,
                    log_path,
                    input_fn,
                    print_fn,
                )
                reply_text, interrupts = _stream_turn(
                    agent,
                    Command(resume={"decisions": decisions}),
                    config,
                    print_fn,
                )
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


def format_recent_logs(
    path: str | Path,
    last: int | None = None,
    level: str | None = None,
    event: str | None = None,
) -> str:
    """Format filtered or trailing log entries from the JSONL log file for terminal reading."""
    target = Path(path)
    if not target.exists():
        return "No log file found."

    if not target.read_text(encoding="utf-8").strip():
        return "Log file is empty."

    selected = filter_logs(target, level=level, event=event, last=last)
    if not selected:
        return "No matching log entries found."

    formatted: list[str] = []
    for entry in selected:
        ts = entry.get("time", "")
        lvl = entry.get("level", "")
        evt = entry.get("event", "")
        thread_id = entry.get("thread_id", "-")
        extras = {
            k: v
            for k, v in entry.items()
            if k not in ("time", "level", "event", "thread_id")
        }
        detail = json.dumps(extras, ensure_ascii=False) if extras else ""
        formatted.append(f"[{ts}] {lvl:<7} {evt} (chat={thread_id}) {detail}".rstrip())
    return "\n".join(formatted)


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(prog="copilot.cli", description="QuickBasket Support Copilot CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    chat_parser = subparsers.add_parser("chat", help="Start interactive staff support chat")
    chat_parser.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    logs_parser = subparsers.add_parser("logs", help="View log summary or filtered log lines")
    logs_parser.add_argument("--last", type=int, default=None, help="Show the last N log entries")
    logs_parser.add_argument("--level", default=None, help="Filter log entries by level (e.g. INFO, WARNING, ERROR)")
    logs_parser.add_argument("--event", default=None, help="Filter log entries by event name")
    logs_parser.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    triage_parser = subparsers.add_parser("triage", help="Classify a single customer message")
    triage_parser.add_argument("message", help="Customer message to classify")

    rebuild_parser = subparsers.add_parser("rebuild-index", help="Rebuild the help center vector index")
    rebuild_parser.add_argument("--folder", default="data/help", help="Help center Markdown folder")
    rebuild_parser.add_argument("--index", default=None, help="Target Pinecone index name")

    staff_parser = subparsers.add_parser("staff", help="Staff ticket desk commands")
    staff_sub = staff_parser.add_subparsers(dest="staff_command", required=True)

    staff_tickets = staff_sub.add_parser("tickets", help="List open tickets (urgent first, then oldest)")
    staff_tickets.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    staff_ticket = staff_sub.add_parser("ticket", help="Show full details of one ticket")
    staff_ticket.add_argument("ticket_id", help="Ticket ID (e.g. T-0001)")
    staff_ticket.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    staff_reply = staff_sub.add_parser("reply", help="Reply to a ticket (sets status to waiting_on_customer)")
    staff_reply.add_argument("ticket_id", help="Ticket ID (e.g. T-0001)")
    staff_reply.add_argument("text", help="Reply text for the customer")
    staff_reply.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    staff_status = staff_sub.add_parser("status", help="Change ticket status")
    staff_status.add_argument("ticket_id", help="Ticket ID (e.g. T-0001)")
    staff_status.add_argument("status", help="New status")
    staff_status.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    staff_approve = staff_sub.add_parser("approve", help="Approve and pay a refund ticket")
    staff_approve.add_argument("ticket_id", help="Ticket ID (e.g. T-0001)")
    staff_approve.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    staff_reject = staff_sub.add_parser("reject", help="Reject a refund ticket with a reason")
    staff_reject.add_argument("ticket_id", help="Ticket ID (e.g. T-0001)")
    staff_reject.add_argument("reason", help="Rejection reason for the customer")
    staff_reject.add_argument("--log-path", default=str(DEFAULT_LOG_PATH), help="Path to JSONL log file")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "chat":
        model = get_model()
        store = Store()
        agent = build_agent(model, store, log_path=args.log_path)
        run_chat(agent, log_path=args.log_path, store=store)
        return 0

    if args.command == "logs":
        if args.last is not None or args.level is not None or args.event is not None:
            print(format_recent_logs(args.log_path, last=args.last, level=args.level, event=args.event))
        else:
            print(format_log_summary(summarize_logs(args.log_path)))
        return 0

    if args.command == "triage":
        model = get_model()
        result = triage_message(args.message, model)
        print(result.model_dump_json(indent=2))
        flush_traces()
        return 0

    if args.command == "rebuild-index":
        load_dotenv()
        index_name = (
            args.index
            or os.getenv("PINECONE_INDEX", "").strip()
            or DEFAULT_COLLECTION
        )
        embeddings = get_embeddings()
        client = get_vector_client()
        stats = build_index(client, embeddings, collection=index_name, folder=args.folder)
        print(f"Indexed {stats['pages']} pages into {stats['chunks']} chunks (index={index_name}).")
        return 0

    if args.command == "staff":
        return _handle_staff_command(args)

    return 1


def _handle_staff_command(args: argparse.Namespace) -> int:
    """Execute a Phase 2 staff desk CLI subcommand (T11, T12)."""
    load_dotenv()
    db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
    desk = TicketDesk(db_path=db_path)
    log_path = getattr(args, "log_path", str(DEFAULT_LOG_PATH))

    if args.staff_command == "tickets":
        rows = desk.open_tickets()
        if not rows:
            print("No open tickets.")
            return 0
        for t in rows:
            overdue_tag = " [OVERDUE]" if t.get("is_overdue") else ""
            sla_tag = f"SLA:{t.get('sla_hours', 24)}h"
            print(
                f"{t['ticket_id']} | {t['priority'].upper():<6} | {sla_tag}{overdue_tag} | "
                f"{t['status']} | {t['customer_id']} | {t['summary']}"
            )
        return 0

    if args.staff_command == "ticket":
        ticket = desk.get(args.ticket_id)
        if ticket is None:
            print(f"Ticket {args.ticket_id} not found.")
            return 1
        print(json.dumps(ticket, indent=2, ensure_ascii=False))
        return 0

    if args.staff_command == "reply":
        res = desk.reply(args.ticket_id, args.text)
        if not res.get("ok"):
            print(res.get("error", "Failed to reply."))
            return 1
        ticket = desk.get(args.ticket_id)
        log_event(
            log_path,
            "ticket_updated",
            customer_id=ticket["customer_id"] if ticket else None,
            ticket_id=args.ticket_id.upper(),
            action="reply",
            status="waiting_on_customer",
        )
        print(f"Replied to {args.ticket_id.upper()} (status: waiting_on_customer).")
        return 0

    if args.staff_command == "status":
        res = desk.set_status(args.ticket_id, args.status)
        if not res.get("ok"):
            print(res.get("error", "Failed to update status."))
            return 1
        ticket = desk.get(args.ticket_id)
        log_event(
            log_path,
            "ticket_updated",
            customer_id=ticket["customer_id"] if ticket else None,
            ticket_id=args.ticket_id.upper(),
            action="status",
            status=args.status,
        )
        print(f"Updated {args.ticket_id.upper()} status to {args.status}.")
        return 0

    if args.staff_command == "approve":
        store = Store(db_path=db_path)
        res = approve_refund_ticket(desk, store, args.ticket_id)
        if not res.get("ok"):
            print(res.get("error", "Refund approval failed."))
            return 1
        ticket = desk.get(args.ticket_id)
        log_event(
            log_path,
            "refund_paid",
            customer_id=ticket["customer_id"] if ticket else None,
            ticket_id=args.ticket_id.upper(),
            refund_id=res["refund_id"],
            amount=res["amount"],
        )
        print(f"Approved {args.ticket_id.upper()}: {res['refund_id']} (Rs {res['amount']}).")
        return 0

    if args.staff_command == "reject":
        res = reject_refund_ticket(desk, args.ticket_id, args.reason)
        if not res.get("ok"):
            print(res.get("error", "Refund rejection failed."))
            return 1
        ticket = desk.get(args.ticket_id)
        log_event(
            log_path,
            "ticket_updated",
            customer_id=ticket["customer_id"] if ticket else None,
            ticket_id=args.ticket_id.upper(),
            action="reject",
            status="resolved",
        )
        print(f"Rejected {args.ticket_id.upper()} (resolved).")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
