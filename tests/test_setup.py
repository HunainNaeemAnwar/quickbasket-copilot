"""Setup tests for S1-S7 (data loading, fake model in agent, env config)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage
from langchain_core.tools import tool

from copilot.config import get_model, store_today
from tests.fakes import FakeChatModel, make_tool_call_message

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def test_S7a_data_files_load() -> None:
    """Verify orders.json has 25 orders and products.json has 20 products."""
    orders = json.loads((DATA_DIR / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((DATA_DIR / "products.json").read_text(encoding="utf-8"))

    assert isinstance(orders, list)
    assert len(orders) == 25
    assert isinstance(products, list)
    assert len(products) == 20


def test_S7b_fake_model_works_inside_agent_with_tool() -> None:
    """Verify FakeChatModel works inside create_agent and executes one tool call."""
    observed: list[str] = []

    @tool
    def lookup_order(order_id: str) -> str:
        """Look up a sample order by ID."""
        observed.append(order_id)
        return f"Order {order_id} is delivered."

    fake_model = FakeChatModel(
        responses=[
            make_tool_call_message("lookup_order", {"order_id": "QB-1001"}),
            "Order QB-1001 has been delivered.",
        ]
    )

    agent = create_agent(model=fake_model, tools=[lookup_order])
    result = agent.invoke({"messages": [HumanMessage(content="Check QB-1001")]})

    assert observed == ["QB-1001"]
    assert len(fake_model.calls) == 2
    assert result["messages"][-1].content == "Order QB-1001 has been delivered."


def test_S7c_settings_read_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify store_today() and get_model() read settings from environment."""
    monkeypatch.setattr("copilot.config.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setenv("STORE_TODAY", "2026-12-25")
    assert store_today() == "2026-12-25"

    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.setenv("MODEL", "google_genai:gemini-3.1-flash-lite")
    with pytest.raises(ValueError, match="GOOGLE_API_KEY"):
        get_model()

    monkeypatch.setenv("GOOGLE_API_KEY", "test-key-not-real")
    monkeypatch.delenv("MODEL", raising=False)
    with pytest.raises(ValueError, match="MODEL"):
        get_model()
