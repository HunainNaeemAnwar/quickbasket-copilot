"""Fake chat model for offline unit and integration tests."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field


def make_tool_call_message(
    name: str,
    args: dict[str, Any],
    call_id: str = "call_1",
    content: str = "",
) -> AIMessage:
    """Build an AIMessage containing a single scripted tool call."""
    return AIMessage(
        content=content,
        tool_calls=[{"name": name, "args": args, "id": call_id, "type": "tool_call"}],
    )


class FakeChatModel(BaseChatModel):
    """Scripted fake chat model compatible with LangChain's create_agent.

    Never makes network calls. Returns scripted replies in order (plain text,
    AIMessage with tool calls, or structured objects via with_structured_output),
    and records every message list it receives in `calls`.
    """

    responses: list[Any] = Field(default_factory=list)
    calls: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        """Return identifier for this fake chat model."""
        return "fake-chat-model"

    def _next_response(self) -> Any:
        if not self.responses:
            raise RuntimeError("FakeChatModel has no more scripted responses.")
        return self.responses.pop(0)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        """Record incoming messages and return the next scripted AIMessage."""
        self.calls.append(list(messages))
        raw = self._next_response()

        if isinstance(raw, AIMessage):
            message = raw
        elif isinstance(raw, str):
            message = AIMessage(content=raw)
        else:
            message = AIMessage(content=str(raw))

        return ChatResult(generations=[ChatGeneration(message=message)])

    def bind_tools(
        self,
        tools: Sequence[dict[str, Any] | type | BaseTool | Any],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> FakeChatModel:
        """Record bound tools and return self so create_agent uses this instance."""
        self.bound_tools.append(list(tools))
        return self

    def with_structured_output(
        self,
        schema: type[BaseModel] | dict[str, Any],
        **kwargs: Any,
    ) -> Runnable[Any, Any]:
        """Return a Runnable that records messages and yields the next scripted object."""

        def _invoke(input_value: Any) -> Any:
            if isinstance(input_value, list):
                self.calls.append(list(input_value))
            elif isinstance(input_value, str):
                self.calls.append([HumanMessage(content=input_value)])
            elif hasattr(input_value, "to_messages"):
                self.calls.append(list(input_value.to_messages()))
            else:
                self.calls.append([HumanMessage(content=str(input_value))])

            raw = self._next_response()
            if isinstance(schema, type) and issubclass(schema, BaseModel):
                if isinstance(raw, schema):
                    return raw
                if isinstance(raw, dict):
                    return schema.model_validate(raw)
            return raw

        return RunnableLambda(_invoke)
