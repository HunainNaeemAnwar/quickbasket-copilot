"""Tests for copilot/agent.py (Feature 2: R24-R29, L5)."""

import json
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from copilot.agent import TOOL_NAMES, build_agent
from copilot.store import Store
from tests.fakes import FakeChatModel, make_tool_call_message


def test_R24a_tool_names_and_store_tool_execution(tmp_path: Path) -> None:
    """TOOL_NAMES has the exact 5 tools and the agent executes them against Store."""
    assert TOOL_NAMES == [
        "get_order",
        "find_products",
        "check_refund",
        "issue_refund",
        "create_ticket",
    ]

    store = Store()
    model = FakeChatModel(
        responses=[
            make_tool_call_message("get_order", {"order_id": "qb1001"}, "tc-1"),
            AIMessage(content="Order QB-1001 is delivered."),
        ]
    )
    agent = build_agent(model, store, log_path=tmp_path / "copilot.jsonl")

    result = agent.invoke(
        {"messages": [HumanMessage(content="Check order qb1001")]},
        config={"configurable": {"thread_id": "t-1"}},
    )
    assert result["messages"][-1].content == "Order QB-1001 is delivered."
    # Second model call should have seen the ToolMessage with QB-1001
    second_call_msgs = model.calls[1]
    assert any("QB-1001" in str(getattr(m, "content", "")) for m in second_call_msgs)


def test_R25a_system_prompt_includes_policies_and_rules(tmp_path: Path) -> None:
    """System prompt includes data/policies.md and core behavioral rules."""
    store = Store()
    model = FakeChatModel(responses=[AIMessage(content="Hello! How can I help with QuickBasket?")])
    agent = build_agent(model, store, log_path=tmp_path / "copilot.jsonl")

    agent.invoke(
        {"messages": [HumanMessage(content="Hi")]},
        config={"configurable": {"thread_id": "t-1"}},
    )

    first_call_msgs = model.calls[0]
    system_msgs = [m for m in first_call_msgs if isinstance(m, SystemMessage)]
    assert system_msgs, "Expected a SystemMessage in the model input"
    prompt_text = system_msgs[0].content.lower()
    assert "quickbasket" in prompt_text
    assert "rs 150" in prompt_text
    assert "check_refund" in prompt_text
    assert "create_ticket" in prompt_text


def test_R26a_memory_per_thread_and_isolation(tmp_path: Path) -> None:
    """Same thread_id remembers prior turns; different thread_id and agents are isolated."""
    store1 = Store()
    model1 = FakeChatModel(
        responses=[
            AIMessage(content="Got it, Ali."),
            AIMessage(content="Your name is Ali."),
            AIMessage(content="I don't know your name yet."),
        ]
    )
    agent1 = build_agent(model1, store1, log_path=tmp_path / "a1.jsonl")

    agent1.invoke(
        {"messages": [HumanMessage(content="My name is Ali")]},
        config={"configurable": {"thread_id": "chat-A"}},
    )
    agent1.invoke(
        {"messages": [HumanMessage(content="What is my name?")]},
        config={"configurable": {"thread_id": "chat-A"}},
    )
    # Turn 2 on chat-A must include turn 1's message
    turn2_contents = [getattr(m, "content", "") for m in model1.calls[1]]
    assert any("My name is Ali" in str(c) for c in turn2_contents)

    # New thread_id chat-B must NOT see chat-A's messages
    agent1.invoke(
        {"messages": [HumanMessage(content="What is my name?")]},
        config={"configurable": {"thread_id": "chat-B"}},
    )
    chat_b_contents = [getattr(m, "content", "") for m in model1.calls[2]]
    assert not any("My name is Ali" in str(c) for c in chat_b_contents)


def test_L5a_tool_call_logged_with_masked_args(tmp_path: Path) -> None:
    """Tool calls are logged with masked args, ok=True, ms, and thread_id."""
    log_file = tmp_path / "copilot.jsonl"
    store = Store()
    model = FakeChatModel(
        responses=[
            make_tool_call_message(
                "create_ticket",
                {
                    "summary": "Customer 0300-1234567 needs help",
                    "category": "other",
                    "priority": "normal",
                    "order_id": "QB-1001",
                },
                "tc-ticket",
            ),
            AIMessage(content="Ticket T-0001 created."),
        ]
    )
    agent = build_agent(model, store, log_path=log_file)

    agent.invoke(
        {"messages": [HumanMessage(content="Create a ticket")]},
        config={"configurable": {"thread_id": "t-log"}},
    )

    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    tool_logs = [entry for entry in lines if entry["event"] == "tool_call"]
    assert len(tool_logs) == 1
    entry = tool_logs[0]
    assert entry["tool"] == "create_ticket"
    assert entry["ok"] is True
    assert entry["thread_id"] == "t-log"
    assert isinstance(entry["ms"], int) and entry["ms"] >= 0
    assert "0300-1234567" not in entry["args"]["summary"]
    assert "[PHONE]" in entry["args"]["summary"]


def test_R28a_broken_tool_logs_error_and_continues(tmp_path: Path) -> None:
    """If a tool raises an exception, the agent logs the error and continues without crashing."""
    log_file = tmp_path / "copilot.jsonl"
    store = Store()

    def broken_get_order(order_id: str) -> dict | None:
        raise RuntimeError("Database connection failed")

    store.get_order = broken_get_order  # type: ignore[method-assign]

    model = FakeChatModel(
        responses=[
            make_tool_call_message("get_order", {"order_id": "QB-1001"}, "tc-err"),
            AIMessage(content="Sorry, I could not look up that order. Would you like me to create a ticket?"),
        ]
    )
    agent = build_agent(model, store, log_path=log_file)

    result = agent.invoke(
        {"messages": [HumanMessage(content="Where is QB-1001?")]},
        config={"configurable": {"thread_id": "t-err"}},
    )

    assert "ticket" in result["messages"][-1].content.lower()

    lines = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    tool_logs = [e for e in lines if e["event"] == "tool_call"]
    error_logs = [e for e in lines if e["event"] == "error"]
    assert len(tool_logs) == 1 and tool_logs[0]["ok"] is False
    assert len(error_logs) == 1 and error_logs[0]["level"] == "ERROR"


def test_R27a_cli_chat_shows_tools_supports_new_and_exit(tmp_path: Path) -> None:
    """CLI chat prints tool progress, logs message_in/message_out, and handles new/exit."""
    from copilot.cli import run_chat

    log_file = tmp_path / "copilot.jsonl"
    store = Store()
    model = FakeChatModel(
        responses=[
            make_tool_call_message("get_order", {"order_id": "QB-1001"}, "tc-cli"),
            AIMessage(content="Order QB-1001 was delivered."),
            AIMessage(content="Fresh chat ready."),
        ]
    )
    agent = build_agent(model, store, log_path=log_file)

    inputs = iter(["Check QB-1001", "new", "Hi", "exit"])
    outputs: list[str] = []

    run_chat(agent, log_path=log_file, input_fn=lambda _: next(inputs), print_fn=outputs.append)

    joined = "\n".join(outputs)
    assert "[tool] get_order" in joined
    assert "Copilot: Order QB-1001 was delivered." in joined
    assert "Started a new chat" in joined
    assert "Copilot: Fresh chat ready." in joined
    assert "Goodbye!" in joined

    entries = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
    in_threads = [e["thread_id"] for e in entries if e["event"] == "message_in"]
    assert len(in_threads) == 2
    assert in_threads[0] != in_threads[1]


def test_C1a_cli_chat_slash_commands_inspect_store_without_calling_model(tmp_path: Path) -> None:
    """In-chat /help, /tickets, and /refunds inspect session store without calling the AI model."""
    from copilot.cli import run_chat

    log_file = tmp_path / "copilot.jsonl"
    store = Store()
    model = FakeChatModel(responses=[])
    agent = build_agent(model, store, log_path=log_file)

    inputs = iter(["/help", "/tickets", "/refunds", "exit"])
    outputs: list[str] = []
    run_chat(agent, log_path=log_file, input_fn=lambda _: next(inputs), print_fn=outputs.append, store=store)

    joined_empty = "\n".join(outputs)
    assert "/tickets" in joined_empty
    assert "/refunds" in joined_empty
    assert "No tickets created in this session." in joined_empty
    assert "No refunds issued in this session." in joined_empty
    assert len(model.calls) == 0
    assert not log_file.exists()

    assert store.create_ticket("Rider was late", "delivery_problem", "high", order_id="QB-1001")["ok"] is True
    assert store.issue_refund("QB-1001", "F-102", "damaged")["ok"] is True

    inputs2 = iter(["/tickets", "/refunds", "exit"])
    outputs2: list[str] = []
    run_chat(agent, log_path=log_file, input_fn=lambda _: next(inputs2), print_fn=outputs2.append, store=store)

    joined_populated = "\n".join(outputs2)
    assert "T-0001" in joined_populated
    assert "Rider was late" in joined_populated
    assert "RF-0001" in joined_populated
    assert "QB-1001" in joined_populated
    assert len(model.calls) == 0
    assert not log_file.exists()
