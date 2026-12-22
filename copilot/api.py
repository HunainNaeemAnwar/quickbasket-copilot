"""FastAPI HTTP backend for QuickBasket Support Copilot (B1-B6)."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from copilot.agent import build_agent
from copilot.cli import _extract_reply_text
from copilot.config import get_model
from copilot.logs import filter_logs, log_event, summarize_logs
from copilot.store import Store
from copilot.triage import TicketTriage, triage_message


class ChatRequest(BaseModel):
    """Incoming customer message payload for POST /chat."""

    message: str
    thread_id: str | None = None


class ApprovalDecision(BaseModel):
    """Single staff approval decision for a paused tool call."""

    decision: Literal["approve", "reject"]
    reason: str | None = None


class ApproveRequest(BaseModel):
    """Staff decision payload to resume a paused chat thread."""

    thread_id: str
    decisions: list[ApprovalDecision] = Field(min_length=1)


class PendingApproval(BaseModel):
    """Pending tool call awaiting staff approval."""

    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    """Response payload for POST /chat and POST /chat/approve."""

    status: Literal["ok", "approval_required"]
    thread_id: str
    reply: str = ""
    tools_used: list[str] = Field(default_factory=list)
    pending_approvals: list[PendingApproval] = Field(default_factory=list)


class TriageRequest(BaseModel):
    """Incoming customer message payload for POST /triage."""

    message: str


def _extract_pending_approvals(interrupts: list[Any]) -> list[PendingApproval]:
    """Extract pending tool approval requests from LangGraph interrupt payloads."""
    pending: list[PendingApproval] = []
    for intr in interrupts:
        value = getattr(intr, "value", intr)
        action_requests = value.get("action_requests", []) if isinstance(value, dict) else []
        for req in action_requests:
            tool_name = str(req.get("name", "issue_refund"))
            tool_args = req.get("args") or {}
            pending.append(PendingApproval(tool=tool_name, args=dict(tool_args)))
    return pending


def _run_agent_stream(
    agent: Any,
    payload: Any,
    config: dict[str, Any],
) -> tuple[str, list[str], list[PendingApproval]]:
    """Run one agent stream turn and collect (reply_text, tools_used, pending_approvals)."""
    reply_text = ""
    tools_used: list[str] = []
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
                        tools_used.append(str(name))
            candidate = _extract_reply_text(messages)
            if candidate:
                reply_text = candidate

    return reply_text, tools_used, _extract_pending_approvals(interrupts)


def _get_or_init_model(app: FastAPI) -> BaseChatModel:
    """Lazily resolve and cache the chat model on app.state."""
    if app.state.model is None:
        app.state.model = get_model()
    return app.state.model


def _get_or_init_agent(app: FastAPI) -> Any:
    """Lazily build and cache the copilot agent on app.state."""
    if app.state.agent is None:
        model = _get_or_init_model(app)
        app.state.agent = build_agent(
            model,
            app.state.store,
            log_path=app.state.log_path,
        )
    return app.state.agent


def create_app(
    model: BaseChatModel | None = None,
    store: Store | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
) -> FastAPI:
    """Create a FastAPI application with injected store, model, and log path."""
    app = FastAPI(title="QuickBasket Support Copilot API", version="0.1.0")
    app.state.model = model
    app.state.store = store or Store()
    app.state.log_path = Path(log_path)
    app.state.agent = None

    @app.get("/health")
    def health() -> dict[str, str]:
        """Return service status and current store date (B1)."""
        return {"status": "ok", "today": app.state.store._today.isoformat()}

    @app.get("/orders/{order_id}")
    def get_order(order_id: str) -> dict[str, Any]:
        """Look up an order by ID with masked PII, or 404 when missing (B1)."""
        order = app.state.store.get_order(order_id)
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    @app.get("/products")
    def find_products(
        q: Annotated[str, Query(description="Product name or SKU query")] = "",
    ) -> dict[str, list[dict[str, Any]]]:
        """Search up to 5 matching products (B1)."""
        return {"products": app.state.store.find_products(q)}

    @app.get("/tickets")
    def list_tickets() -> dict[str, list[dict[str, Any]]]:
        """Return all tickets recorded in the current store (B1)."""
        return {"tickets": app.state.store.list_tickets()}

    @app.get("/refunds")
    def list_refunds() -> dict[str, list[dict[str, Any]]]:
        """Return all refunds recorded in the current store (B1)."""
        return {"refunds": app.state.store.list_refunds()}

    @app.post("/chat", response_model=ChatResponse)
    def chat(req: ChatRequest) -> ChatResponse:
        """Process one customer message in a chat thread with guardrails and HITL (B2)."""
        thread_id = req.thread_id or uuid.uuid4().hex[:8]
        log_event(
            app.state.log_path,
            "message_in",
            thread_id=thread_id,
            text=req.message,
            chars=len(req.message),
        )

        agent = _get_or_init_agent(app)
        config = {"configurable": {"thread_id": thread_id}}
        try:
            reply_text, tools_used, pending = _run_agent_stream(
                agent,
                {"messages": [HumanMessage(content=req.message)]},
                config,
            )
        except Exception as exc:
            log_event(
                app.state.log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                where="api.chat",
                error=str(exc),
            )
            reply_text = "Sorry, something went wrong. Please try again or start a new chat."
            log_event(app.state.log_path, "message_out", thread_id=thread_id, text=reply_text)
            return ChatResponse(status="ok", thread_id=thread_id, reply=reply_text)

        if pending:
            return ChatResponse(
                status="approval_required",
                thread_id=thread_id,
                reply="",
                tools_used=tools_used,
                pending_approvals=pending,
            )

        log_event(app.state.log_path, "message_out", thread_id=thread_id, text=reply_text)
        return ChatResponse(
            status="ok",
            thread_id=thread_id,
            reply=reply_text,
            tools_used=tools_used,
            pending_approvals=[],
        )

    @app.post("/chat/approve", response_model=ChatResponse)
    def chat_approve(req: ApproveRequest) -> ChatResponse:
        """Submit staff approve/reject decisions to resume a paused refund thread (B3)."""
        resume_decisions: list[dict[str, Any]] = []
        for item in req.decisions:
            default_reason = (
                "Approved by staff" if item.decision == "approve" else "Rejected by staff"
            )
            reason = (item.reason or "").strip() or default_reason
            log_event(
                app.state.log_path,
                "approval",
                thread_id=req.thread_id,
                tool="issue_refund",
                decision=item.decision,
                reason=reason,
            )
            if item.decision == "approve":
                resume_decisions.append({"type": "approve"})
            else:
                resume_decisions.append({"type": "reject", "message": reason})

        agent = _get_or_init_agent(app)
        config = {"configurable": {"thread_id": req.thread_id}}
        try:
            reply_text, tools_used, pending = _run_agent_stream(
                agent,
                Command(resume={"decisions": resume_decisions}),
                config,
            )
        except Exception as exc:
            log_event(
                app.state.log_path,
                "error",
                level="ERROR",
                thread_id=req.thread_id,
                where="api.chat.approve",
                error=str(exc),
            )
            reply_text = "Sorry, something went wrong. Please try again or start a new chat."
            log_event(app.state.log_path, "message_out", thread_id=req.thread_id, text=reply_text)
            return ChatResponse(status="ok", thread_id=req.thread_id, reply=reply_text)

        if pending:
            return ChatResponse(
                status="approval_required",
                thread_id=req.thread_id,
                reply="",
                tools_used=tools_used,
                pending_approvals=pending,
            )

        if reply_text:
            log_event(app.state.log_path, "message_out", thread_id=req.thread_id, text=reply_text)
        return ChatResponse(
            status="ok",
            thread_id=req.thread_id,
            reply=reply_text,
            tools_used=tools_used,
            pending_approvals=[],
        )

    @app.post("/triage", response_model=TicketTriage)
    def triage(req: TriageRequest) -> TicketTriage:
        """Classify a customer message into structured triage fields with R20-R23 rules (B4)."""
        model = _get_or_init_model(app)
        return triage_message(req.message, model)

    @app.get("/logs/summary")
    def logs_summary() -> dict[str, int]:
        """Return the 8-counter audit log summary (B5)."""
        return summarize_logs(app.state.log_path)

    @app.get("/logs")
    def logs_entries(
        level: Annotated[str | None, Query(description="Filter by log level")] = None,
        event: Annotated[str | None, Query(description="Filter by event name")] = None,
        last: Annotated[int | None, Query(ge=1, description="Number of trailing entries")] = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Return filtered audit log entries (B5)."""
        entries = filter_logs(app.state.log_path, level=level, event=event, last=last)
        return {"entries": entries}

    return app


app = create_app()
