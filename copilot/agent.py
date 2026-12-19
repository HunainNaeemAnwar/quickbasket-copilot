"""QuickBasket Support Copilot agent builder using LangChain 1.x."""

import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ToolCallRequest, wrap_tool_call
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool, tool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from copilot.logs import log_event
from copilot.store import Store

TOOL_NAMES: list[str] = [
    "get_order",
    "find_products",
    "check_refund",
    "issue_refund",
    "create_ticket",
]

_DEFAULT_POLICIES_PATH = Path(__file__).resolve().parent.parent / "data" / "policies.md"


def _load_system_prompt(policies_path: Path = _DEFAULT_POLICIES_PATH) -> str:
    """Build the copilot system prompt including store policies and behavior rules."""
    policies = policies_path.read_text(encoding="utf-8").strip()
    rules = (
        "You are QuickBasket Support Copilot, assisting support staff in Karachi.\n\n"
        "Behavior rules:\n"
        "- Use tools for every order, product, refund, or ticket fact. Never invent order details.\n"
        "- Always call check_refund before promising or issuing a refund.\n"
        "- Reply in the customer's language (English, Urdu, or Roman Urdu).\n"
        "- Talk only about QuickBasket orders, products, delivery, refunds, and support.\n"
        "- Create a ticket with create_ticket when you cannot solve a problem (for example, order cancellation).\n"
        "- If a tool returns an error, apologise politely and offer to create a support ticket.\n"
    )
    return f"{rules}\n{policies}"


def _make_tools(store: Store) -> list[BaseTool]:
    """Create the 5 Store-backed LangChain tools bound to a specific Store instance."""

    @tool
    def get_order(order_id: str) -> str:
        """Look up a QuickBasket order by order ID (e.g. QB-1001, qb1001).

        Use this whenever the customer asks about an order status, items, or delivery.
        Args:
            order_id: Order ID in any common format.
        """
        order = store.get_order(order_id)
        if order is None:
            return "not found"
        return json.dumps(order, ensure_ascii=False)

    @tool
    def find_products(query: str) -> str:
        """Search QuickBasket products by name or SKU (returns up to 5 matches).

        Use this when the customer asks about product availability, prices, or SKUs.
        Args:
            query: Search keyword or SKU fragment.
        """
        products = store.find_products(query)
        return json.dumps(products, ensure_ascii=False)

    @tool
    def check_refund(order_id: str, sku: str, reason: str) -> str:
        """Check whether an item line in an order is eligible for a refund and calculate the amount.

        Always call this before promising or issuing a refund.
        Args:
            order_id: Order ID (e.g. QB-1001).
            sku: Product SKU on the order (e.g. F-102).
            reason: Refund reason (damaged, wrong_item, missing, expired, not_working, changed_mind).
        """
        result = store.check_refund(order_id, sku, reason)
        return json.dumps(result, ensure_ascii=False)

    @tool
    def issue_refund(order_id: str, sku: str, reason: str) -> str:
        """Issue a refund for one item line on a delivered order.

        Re-checks all refund eligibility rules before recording the refund.
        Args:
            order_id: Order ID (e.g. QB-1001).
            sku: Product SKU on the order.
            reason: Refund reason.
        """
        result = store.issue_refund(order_id, sku, reason)
        return json.dumps(result, ensure_ascii=False)

    @tool
    def create_ticket(
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> str:
        """Create a support ticket for staff follow-up.

        Use this when a problem cannot be solved directly (e.g. order cancellation, escalation).
        Args:
            summary: Short description of the issue.
            category: One of order_status, refund, delivery_problem, product_question, complaint, other.
            priority: One of low, normal, high, urgent.
            order_id: Optional related order ID.
        """
        result = store.create_ticket(summary, category, priority, order_id=order_id)
        return json.dumps(result, ensure_ascii=False)

    return [get_order, find_products, check_refund, issue_refund, create_ticket]


def _extract_thread_id(request: ToolCallRequest) -> str | None:
    """Safely read thread_id from the LangGraph runtime config if present."""
    runtime = getattr(request, "runtime", None)
    config = getattr(runtime, "config", None) or {}
    configurable = config.get("configurable") or {}
    thread_id = configurable.get("thread_id")
    return str(thread_id) if thread_id is not None else None


def _make_tool_middleware(log_path: str | Path) -> AgentMiddleware[Any, Any]:
    """Create middleware that logs every tool call and catches tool errors gracefully."""

    @wrap_tool_call
    def log_and_guard_tools(
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Any],
    ) -> Any:
        tool_call = request.tool_call
        tool_name = str(tool_call.get("name", "unknown"))
        args = tool_call.get("args") or {}
        tool_call_id = str(tool_call.get("id", ""))
        thread_id = _extract_thread_id(request)

        start = time.perf_counter()
        try:
            result = handler(request)
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000)
            log_event(
                log_path,
                "tool_call",
                thread_id=thread_id,
                tool=tool_name,
                args=args,
                ok=False,
                ms=elapsed_ms,
            )
            log_event(
                log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where=f"tool:{tool_name}",
                error=str(exc),
            )
            return ToolMessage(
                content=(
                    f"Tool '{tool_name}' encountered an error: {exc}. "
                    "Please apologise to the customer and offer to create a support ticket."
                ),
                tool_call_id=tool_call_id,
                name=tool_name,
                status="error",
            )

        elapsed_ms = round((time.perf_counter() - start) * 1000)
        is_error = isinstance(result, ToolMessage) and getattr(result, "status", None) == "error"
        log_event(
            log_path,
            "tool_call",
            thread_id=thread_id,
            tool=tool_name,
            args=args,
            ok=not is_error,
            ms=elapsed_ms,
        )
        return result

    return log_and_guard_tools


def build_agent(
    model: BaseChatModel,
    store: Store,
    checkpointer: BaseCheckpointSaver[Any] | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
) -> Any:
    """Build and return the QuickBasket Support Copilot agent."""
    saver = checkpointer if checkpointer is not None else InMemorySaver()
    tools = _make_tools(store)
    system_prompt = _load_system_prompt()
    middleware = [_make_tool_middleware(log_path)]

    return create_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=saver,
        middleware=middleware,
    )
