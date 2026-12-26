"""Offline unit and integration tests for Feature 5: Customer Agent (A1-A7, G14, G17)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from copilot.knowledge import HelpSearch, build_index
from copilot.store import Store
from tests.fakes import (
    FakeChatModel,
    fake_embeddings,
    make_tool_call_message,
    memory_vector_store,
)


class FakeTicketDesk:
    """Minimal in-memory TicketDesk stand-in for offline Feature 5 tests."""

    def __init__(self) -> None:
        self.tickets: list[dict[str, Any]] = []

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ticket_id = f"T-{len(self.tickets) + 1:04d}"
        record = {
            "ticket_id": ticket_id,
            "customer_id": customer_id,
            "reason": reason,
            "summary": summary,
            "category": category,
            "priority": priority or "normal",
            "status": "open",
            "order_id": order_id,
            "staff_reply": None,
            "refund": refund,
        }
        self.tickets.append(record)
        return {
            "ok": True,
            "ticket_id": ticket_id,
            "status": "open",
            "existing": False,
        }

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        return [
            {
                "ticket_id": t["ticket_id"],
                "status": t["status"],
                "summary": t["summary"],
                "order_id": t["order_id"],
                "staff_reply": t["staff_reply"],
            }
            for t in self.tickets
            if t["customer_id"] == customer_id
        ]


def _make_search() -> HelpSearch:
    emb = fake_embeddings()
    vec = memory_vector_store(emb)
    build_index(vec, emb, collection="quickbasket-help", folder="data/help")
    return HelpSearch(vec, emb, collection="quickbasket-help", min_score=0.6)


def test_A1_load_customers_and_check_login() -> None:
    """Verify load_customers indexes by customer_id and check_login validates last 4 digits."""
    from copilot.customer_agent import check_login, load_customers

    customers = load_customers("data/customers.json")
    assert "C-101" in customers
    assert customers["C-101"]["name"] == "Ayesha Siddiqui"

    assert check_login(customers, "C-101", "4567") is True
    assert check_login(customers, "C-101", "0000") is False
    assert check_login(customers, "C-999", "4567") is False
    assert check_login(customers, "C-101", "123") is False


def test_A4_customer_tool_names_has_exact_8_tools() -> None:
    """Verify CUSTOMER_TOOL_NAMES contains the exact 8 customer assistant tools."""
    from copilot.customer_agent import CUSTOMER_TOOL_NAMES

    assert CUSTOMER_TOOL_NAMES == [
        "search_help",
        "get_my_orders",
        "get_order",
        "find_products",
        "check_refund",
        "request_refund",
        "create_ticket",
        "check_my_tickets",
    ]


def test_A3_A7_G14_get_my_orders_and_get_order_enforce_ownership() -> None:
    """Verify customers only see their own orders and get identical not-found for others."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()

    model = FakeChatModel(
        responses=[
            make_tool_call_message("get_my_orders", {}, call_id="c1"),
            make_tool_call_message("get_order", {"order_id": "QB-1002"}, call_id="c2"),
            make_tool_call_message("get_order", {"order_id": "QB-9999"}, call_id="c3"),
            "Only QB-1001 belongs to you.",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)
    result = chat_once(agent, "C-101", "chat-1", "Show my orders and check QB-1002 and QB-9999")

    assert "QB-1001" in result["reply"]
    # Inspect tool messages sent back to model: QB-1002 and QB-9999 must give identical not-found text
    last_call_messages = model.calls[-1]
    tool_outputs = [m.content for m in last_call_messages if m.type == "tool"]
    my_orders = json.loads(tool_outputs[0])
    assert [o["order_id"] for o in my_orders] == ["QB-1001"]
    assert tool_outputs[1] == '"No order found with ID QB-1002."' or json.loads(tool_outputs[1]) == "No order found with ID QB-1002."
    assert json.loads(tool_outputs[1]).replace("QB-1002", "X") == json.loads(tool_outputs[2]).replace("QB-9999", "X")


def test_T8_request_refund_auto_pays_small_and_tickets_large() -> None:
    """Verify request_refund auto-pays <= Rs 1000 and creates a ticket for > Rs 1000."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()

    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "request_refund",
                {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                call_id="r1",
            ),
            "Your refund of Rs 520 has been processed.",
            make_tool_call_message(
                "request_refund",
                {"order_id": "QB-1001", "sku": "G-201", "reason": "damaged"},
                call_id="r2",
            ),
            "A refund ticket has been created for Rs 2350.",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)

    paid_res = chat_once(agent, "C-101", "chat-refund", "Refund F-102 from QB-1001")
    assert paid_res["ticket"] is None
    assert len(store.list_refunds()) == 1
    assert store.list_refunds()[0]["amount"] == 520

    ticket_res = chat_once(agent, "C-101", "chat-refund", "Refund G-201 from QB-1001")
    assert ticket_res["ticket"] is not None
    assert ticket_res["ticket"]["ticket_id"] == "T-0001"
    assert ticket_res["ticket"]["status"] == "open"
    assert len(store.list_refunds()) == 1  # Not paid yet


def test_A6_chat_once_isolates_threads_by_customer_and_chat_id() -> None:
    """Verify different customers with the same chat_id do not share conversation memory."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()

    model = FakeChatModel(
        responses=[
            "Hello Ayesha!",
            "Hello Bilal!",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)

    chat_once(agent, "C-101", "shared-id", "Hi, I am Ayesha")
    chat_once(agent, "C-102", "shared-id", "Hi, I am Bilal")

    # Second call should NOT contain Ayesha's message from C-101:shared-id
    second_call_contents = [str(m.content) for m in model.calls[1]]
    assert not any("Ayesha" in text for text in second_call_contents)


def test_A9_chat_once_extracts_sources_from_search_help() -> None:
    """Verify chat_once returns sources from search_help tool outputs in the current turn."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers
    from copilot.knowledge import load_help_pages, split_pages

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()
    target_chunk = next(
        c for c in split_pages(load_help_pages("data/help"))
        if c.metadata["file"] == "07-refund-policy.md"
    )

    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "search_help",
                {"query": target_chunk.page_content},
                call_id="s1",
            ),
            "From: Refund policy",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)
    res = chat_once(agent, "C-101", "chat-help", "What is the refund policy?")

    assert "From: Refund policy" in res["reply"]
    assert len(res["sources"]) >= 1
    assert res["ticket"] is None


def test_G17_request_refund_limited_to_2_calls_per_thread() -> None:
    """Verify ToolCallLimitMiddleware blocks a 3rd request_refund call in the same thread."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()

    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "request_refund",
                {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                call_id="r1",
            ),
            make_tool_call_message(
                "request_refund",
                {"order_id": "QB-1001", "sku": "F-102", "reason": "damaged"},
                call_id="r2",
            ),
            make_tool_call_message(
                "request_refund",
                {"order_id": "QB-1001", "sku": "G-201", "reason": "damaged"},
                call_id="r3",
            ),
            "Refund call limit reached for this chat.",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)
    res = chat_once(agent, "C-101", "chat-limit", "Try 3 refunds")

    assert "limit" in res["reply"].lower()
    # Only 1st paid, 2nd already refunded, 3rd blocked by ToolCallLimitMiddleware (no ticket created)
    assert len(desk.tickets) == 0


def test_X4_T6_new_ticket_is_triaged_and_falls_back_safely_on_error(monkeypatch) -> None:
    """Verify create_ticket runs triage_message and still creates ticket if triage raises."""
    from copilot.customer_agent import build_customer_agent, chat_once, load_customers
    from copilot.tickets import TicketDesk

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = TicketDesk(":memory:")
    search = _make_search()

    def broken_triage(*_args, **_kwargs):
        raise RuntimeError("triage model unavailable")

    monkeypatch.setattr("copilot.customer_agent.triage_message", broken_triage)

    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "create_ticket",
                {"summary": "Kettle sparked!", "reason": "safety", "order_id": "QB-1001"},
                call_id="t_safe",
            ),
            "We created an urgent ticket for you.",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)
    res = chat_once(agent, "C-101", "chat-triage", "Kettle sparked on QB-1001")

    assert res["ticket"] is not None
    saved = desk.get(res["ticket"]["ticket_id"])
    assert saved is not None
    assert saved["priority"] == "urgent"
    assert saved["order_id"] == "QB-1001"


def test_SR3_stream_chat_once_yields_tokens_sources_and_ticket() -> None:
    """Verify stream_chat_once yields token chunks and a final done event with sources and ticket."""
    from copilot.customer_agent import build_customer_agent, load_customers, stream_chat_once

    customers = load_customers("data/customers.json")
    store = Store(today="2026-12-21")
    desk = FakeTicketDesk()
    search = _make_search()

    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "create_ticket",
                {"summary": "Need callback", "reason": "asked_for_human", "order_id": None},
                call_id="t_stream",
            ),
            "Sure, I have created a ticket for our team.",
        ]
    )
    agent = build_customer_agent(model, store, desk, search, customers)
    events = list(stream_chat_once(agent, "C-101", "chat-stream-1", "Please escalate this"))

    token_text = "".join(ev["text"] for ev in events if ev.get("type") == "token")
    done_events = [ev for ev in events if ev.get("type") == "done"]
    assert len(done_events) == 1
    done = done_events[0]
    assert "Sure, I have created a ticket for our team." in token_text
    assert done["reply"] == "Sure, I have created a ticket for our team."
    assert done["ticket"] is not None
    assert done["ticket"]["ticket_id"] == "T-0001"

