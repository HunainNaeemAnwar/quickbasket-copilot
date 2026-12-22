"""Fake chat model for offline unit and integration tests."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.documents import Document
from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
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


def fake_embeddings() -> DeterministicFakeEmbedding:
    """Return a deterministic 64-dim fake embedding model for offline tests."""
    return DeterministicFakeEmbedding(size=64)


def _cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class InMemoryVectorStore:
    """Minimal offline vector store with cosine similarity search for RAG tests."""

    def __init__(self, embeddings: Embeddings) -> None:
        self._embeddings = embeddings
        self._records: list[tuple[Document, list[float]]] = []

    def clear(self) -> None:
        """Remove all stored documents."""
        self._records.clear()

    def add_documents(self, documents: Sequence[Document]) -> None:
        """Embed and store documents in memory."""
        if not documents:
            return
        vectors = self._embeddings.embed_documents([doc.page_content for doc in documents])
        for doc, vec in zip(documents, vectors, strict=True):
            self._records.append((doc, vec))

    def similarity_search_with_score(
        self, query: str, k: int = 3
    ) -> list[tuple[Document, float]]:
        """Return up to k (Document, cosine_score) pairs sorted best-first."""
        if not self._records:
            return []
        query_vec = self._embeddings.embed_query(query)
        scored = [
            (doc, _cosine_similarity(query_vec, vec))
            for doc, vec in self._records
        ]
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:k]


def memory_vector_store(embeddings: Embeddings | None = None) -> InMemoryVectorStore:
    """Create an empty InMemoryVectorStore using fake_embeddings() by default."""
    return InMemoryVectorStore(embeddings or fake_embeddings())
