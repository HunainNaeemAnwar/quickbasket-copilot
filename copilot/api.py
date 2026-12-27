"""FastAPI HTTP backend for QuickBasket Support Copilot (B1-B6)."""

from __future__ import annotations

import json
import os
import secrets
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from copilot.agent import build_agent
from copilot.cli import _extract_reply_text
from copilot.config import get_embeddings, get_model, get_vector_client
from copilot.customer_agent import (
    _triage_safely,
    build_customer_agent,
    chat_once,
    check_login,
    load_customers,
    stream_chat_once,
)
from copilot.knowledge import DEFAULT_COLLECTION, HelpSearch
from copilot.logs import filter_logs, log_event, summarize_logs
from copilot.store import Store
from copilot.tickets import approve_refund_ticket, reject_refund_ticket
from copilot.tracing import build_trace_config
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


class CustomerLoginRequest(BaseModel):
    """Customer login payload for POST /api/login."""

    customer_id: str
    last4: str


class CustomerChatRequest(BaseModel):
    """Customer chat payload for POST /api/chat."""

    chat_id: str
    message: str


class CustomerChatResponse(BaseModel):
    """Customer chat response payload for POST /api/chat."""

    chat_id: str
    reply: str
    sources: list[str] = Field(default_factory=list)
    ticket: dict[str, str] | None = None


class StaffLoginRequest(BaseModel):
    """Staff login payload for POST /api/staff/login."""

    password: str


class StaffReplyRequest(BaseModel):
    """Staff reply payload for POST /api/staff/tickets/{ticket_id}/reply."""

    text: str


class StaffStatusRequest(BaseModel):
    """Staff status update payload for POST /api/staff/tickets/{ticket_id}/status."""

    status: str


class StaffRejectRequest(BaseModel):
    """Staff refund rejection payload for POST /api/staff/tickets/{ticket_id}/reject."""

    reason: str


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


def _get_or_init_customers(app: FastAPI) -> dict[str, dict[str, Any]]:
    """Lazily load and cache customer records on app.state."""
    if app.state.customers is None:
        app.state.customers = load_customers()
    return app.state.customers


def _get_or_init_search(app: FastAPI) -> HelpSearch:
    """Lazily initialize and cache HelpSearch on app.state."""
    if app.state.search is None:
        collection = os.getenv("PINECONE_INDEX", "").strip() or DEFAULT_COLLECTION
        min_score_raw = os.getenv("MIN_SCORE", "0.6").strip() or "0.6"
        app.state.search = HelpSearch(
            get_vector_client(),
            get_embeddings(),
            collection=collection,
            min_score=float(min_score_raw),
        )
    return app.state.search


def _get_or_init_desk(app: FastAPI) -> Any:
    """Lazily initialize and cache TicketDesk on app.state."""
    if app.state.desk is None:
        from copilot.tickets import TicketDesk

        db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
        app.state.desk = TicketDesk(db_path=db_path)
    return app.state.desk


def _get_or_init_customer_agent(app: FastAPI) -> Any:
    """Lazily build and cache the Phase 2 customer assistant agent on app.state."""
    if app.state.customer_agent is None:
        app.state.customer_agent = build_customer_agent(
            _get_or_init_model(app),
            app.state.store,
            _get_or_init_desk(app),
            _get_or_init_search(app),
            _get_or_init_customers(app),
            log_path=app.state.log_path,
        )
    return app.state.customer_agent


def _require_bearer_session(
    sessions: dict[str, dict[str, str]],
    authorization: str | None,
) -> tuple[str, dict[str, str]]:
    """Validate `Authorization: Bearer <token>` against a session store."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated.")
    token = authorization.removeprefix("Bearer ").strip()
    session = sessions.get(token)
    if session is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    return token, session


def _require_customer_session(
    app: FastAPI,
    authorization: str | None,
) -> tuple[str, dict[str, str]]:
    """Validate customer `Authorization: Bearer <token>` and return (token, session_info)."""
    return _require_bearer_session(app.state.sessions, authorization)


def _require_staff_session(
    app: FastAPI,
    authorization: str | None,
) -> tuple[str, dict[str, str]]:
    """Validate staff `Authorization: Bearer <token>` and return (token, session_info)."""
    return _require_bearer_session(app.state.staff_sessions, authorization)


def _detect_handover_if_available(message: str) -> str | None:
    """Run Feature 6 detect_handover if copilot.tickets is available."""
    try:
        from copilot.tickets import detect_handover
    except ImportError:
        return None
    return detect_handover(message)


def create_app(
    model: BaseChatModel | None = None,
    store: Store | None = None,
    desk: Any = None,
    search: HelpSearch | None = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
    staff_password: str | None = None,
) -> FastAPI:
    """Create a FastAPI application with injected dependencies for Phase 1 & Phase 2."""
    app = FastAPI(title="QuickBasket Support Copilot API", version="0.2.0")
    app.state.model = model
    if store is None:
        db_path = os.getenv("DB_PATH", "db/quickbasket.db").strip() or "db/quickbasket.db"
        store = Store(db_path=db_path)
    app.state.store = store
    app.state.desk = desk
    app.state.search = search
    app.state.customers = customers
    app.state.log_path = Path(log_path)
    app.state.agent = None
    app.state.customer_agent = None
    app.state.sessions: dict[str, dict[str, str]] = {}
    app.state.failed_logins: dict[str, list[float]] = {}
    app.state.chat_timestamps: dict[str, list[float]] = {}
    app.state.staff_sessions: dict[str, dict[str, str]] = {}
    app.state.staff_failed_logins: list[float] = []
    app.state.staff_password = (
        staff_password
        if staff_password is not None
        else os.getenv("STAFF_PASSWORD", "").strip()
    )

    if max_messages is None:
        raw_limit = os.getenv("MAX_MESSAGES_PER_10_MIN", "20").strip() or "20"
        max_messages = int(raw_limit)
    app.state.max_messages = max_messages

    origin_raw = (
        frontend_origin if frontend_origin is not None else os.getenv("FRONTEND_ORIGIN", "").strip()
    )
    origins = [item.strip().rstrip("/") for item in origin_raw.split(",") if item.strip()]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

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
        config = build_trace_config(
            thread_id,
            surface="staff_api",
            run_name="staff_chat",
        )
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
        config = build_trace_config(
            req.thread_id,
            surface="staff_api",
            run_name="staff_chat_approve",
        )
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

    # --- Phase 2 Customer Assistant endpoints (A1-A12, G15-G16) ---

    @app.get("/api/health")
    def api_health() -> dict[str, str]:
        """Phase 2 customer backend health check (A8)."""
        return {"status": "ok"}

    @app.post("/api/login")
    def api_login(req: CustomerLoginRequest) -> dict[str, str]:
        """Authenticate customer ID + last 4 phone digits and issue session token (A1, A2, G16)."""
        cid = req.customer_id.strip()
        now = time.time()
        window_start = now - 600.0
        attempts = [t for t in app.state.failed_logins.get(cid, []) if t >= window_start]
        app.state.failed_logins[cid] = attempts
        if len(attempts) >= 5:
            log_event(
                app.state.log_path,
                "login",
                level="WARNING",
                thread_id="-",
                customer_id=cid,
                ok=False,
                locked=True,
            )
            raise HTTPException(
                status_code=429,
                detail="Too many failed login attempts. Please try again in 10 minutes.",
            )

        customers_map = _get_or_init_customers(app)
        if not check_login(customers_map, cid, req.last4):
            attempts.append(now)
            app.state.failed_logins[cid] = attempts
            log_event(
                app.state.log_path,
                "login",
                level="WARNING",
                thread_id="-",
                customer_id=cid,
                ok=False,
            )
            raise HTTPException(status_code=401, detail="Wrong customer ID or digits.")

        app.state.failed_logins.pop(cid, None)
        token = secrets.token_urlsafe(32)
        name = str(customers_map[cid].get("name", cid))
        app.state.sessions[token] = {"customer_id": cid, "name": name}
        log_event(
            app.state.log_path,
            "login",
            level="INFO",
            thread_id="-",
            customer_id=cid,
            ok=True,
        )
        return {"token": token, "customer_id": cid, "name": name}

    @app.post("/api/logout")
    def api_logout(authorization: Annotated[str | None, Header()] = None) -> dict[str, bool]:
        """Invalidate the current customer session token (A2)."""
        token, _ = _require_customer_session(app, authorization)
        app.state.sessions.pop(token, None)
        return {"ok": True}

    def _prepare_customer_chat_turn(
        req: CustomerChatRequest,
        authorization: str | None,
    ) -> tuple[str, str, dict[str, str] | None]:
        """Validate session, enforce G15 rate limit, log message_in, and run handover check."""
        _, session = _require_customer_session(app, authorization)
        customer_id = session["customer_id"]
        thread_id = f"{customer_id}:{req.chat_id}"

        now = time.time()
        window_start = now - 600.0
        timestamps = [t for t in app.state.chat_timestamps.get(customer_id, []) if t >= window_start]
        if len(timestamps) >= app.state.max_messages:
            log_event(
                app.state.log_path,
                "rate_limited",
                level="WARNING",
                thread_id=thread_id,
                customer_id=customer_id,
            )
            raise HTTPException(
                status_code=429,
                detail="You have sent too many messages. Please wait a few minutes before trying again.",
            )
        timestamps.append(now)
        app.state.chat_timestamps[customer_id] = timestamps

        log_event(
            app.state.log_path,
            "message_in",
            thread_id=thread_id,
            customer_id=customer_id,
            text=req.message,
            chars=len(req.message),
        )

        handover_ticket: dict[str, str] | None = None
        handover_reason = _detect_handover_if_available(req.message)
        if handover_reason is not None:
            desk_obj = _get_or_init_desk(app)
            t_cat, t_prio, t_order, _ = _triage_safely(req.message, app.state.model)
            created = desk_obj.create(
                customer_id=customer_id,
                reason=handover_reason,
                summary=req.message.strip()[:200] or handover_reason,
                category=t_cat,
                priority=t_prio,
                order_id=t_order,
                chat_summary=req.message,
            )
            if created.get("ok"):
                handover_ticket = {
                    "ticket_id": str(created["ticket_id"]),
                    "status": str(created.get("status", "open")),
                }
                log_event(
                    app.state.log_path,
                    "escalated",
                    thread_id=thread_id,
                    customer_id=customer_id,
                    reason=handover_reason,
                    ticket_id=handover_ticket["ticket_id"],
                )
        return customer_id, thread_id, handover_ticket

    def _format_ticket_footer(reply_text: str, ticket: dict[str, str] | None) -> tuple[str, str]:
        """Return (full_reply, extra_footer_chunk) ensuring T9 ticket footer is present."""
        if ticket and (
            ticket["ticket_id"] not in reply_text
            or "Our team replies within 24 hours." not in reply_text
        ):
            footer = f"Ticket {ticket['ticket_id']} ({ticket['status']}). Our team replies within 24 hours."
            prefix = "\n\n" if reply_text else ""
            extra = f"{prefix}{footer}"
            return f"{reply_text}{extra}".strip(), extra
        return reply_text, ""

    @app.post("/api/chat", response_model=CustomerChatResponse)
    def api_chat(
        req: CustomerChatRequest,
        authorization: Annotated[str | None, Header()] = None,
    ) -> CustomerChatResponse:
        """Handle one authenticated customer chat turn with rate limit and handover (A8-A12, G15)."""
        customer_id, thread_id, handover_ticket = _prepare_customer_chat_turn(req, authorization)

        try:
            agent = _get_or_init_customer_agent(app)
            result = chat_once(agent, customer_id, req.chat_id, req.message)
            reply_text = result["reply"]
            sources = result["sources"]
            ticket = result["ticket"] or handover_ticket
        except Exception as exc:
            log_event(
                app.state.log_path,
                "error",
                level="ERROR",
                thread_id=thread_id,
                customer_id=customer_id,
                where="api.customer_chat",
                error=str(exc),
            )
            reply_text = (
                "Sorry, something went wrong on our side. "
                "Please try again or ask to create a support ticket."
            )
            sources = []
            ticket = handover_ticket

        reply_text, _ = _format_ticket_footer(reply_text, ticket)

        log_event(
            app.state.log_path,
            "message_out",
            thread_id=thread_id,
            customer_id=customer_id,
            text=reply_text,
        )
        return CustomerChatResponse(
            chat_id=req.chat_id,
            reply=reply_text,
            sources=sources,
            ticket=ticket,
        )

    @app.post("/api/chat/stream")
    def api_chat_stream(
        req: CustomerChatRequest,
        authorization: Annotated[str | None, Header()] = None,
    ) -> StreamingResponse:
        """Stream one authenticated customer chat turn over SSE (SR1-SR4)."""
        customer_id, thread_id, handover_ticket = _prepare_customer_chat_turn(req, authorization)

        def _sse(event: str, payload: dict[str, Any]) -> str:
            return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

        def event_stream() -> Iterator[str]:
            reply_text = ""
            sources: list[str] = []
            ticket: dict[str, str] | None = handover_ticket

            try:
                agent = _get_or_init_customer_agent(app)
                for ev in stream_chat_once(agent, customer_id, req.chat_id, req.message):
                    if ev.get("type") == "token":
                        yield _sse("token", {"text": str(ev.get("text", ""))})
                        time.sleep(0.02)
                    elif ev.get("type") == "done":
                        reply_text = str(ev.get("reply", ""))
                        sources = list(ev.get("sources") or [])
                        ticket = ev.get("ticket") or handover_ticket
            except Exception as exc:
                log_event(
                    app.state.log_path,
                    "error",
                    level="ERROR",
                    thread_id=thread_id,
                    customer_id=customer_id,
                    where="api.customer_chat_stream",
                    error=str(exc),
                )
                reply_text = (
                    "Sorry, something went wrong on our side. "
                    "Please try again or ask to create a support ticket."
                )
                sources = []
                ticket = handover_ticket
                yield _sse("token", {"text": reply_text})

            reply_text, extra_footer = _format_ticket_footer(reply_text, ticket)
            if extra_footer:
                yield _sse("token", {"text": extra_footer})

            log_event(
                app.state.log_path,
                "message_out",
                thread_id=thread_id,
                customer_id=customer_id,
                text=reply_text,
            )
            yield _sse(
                "done",
                {
                    "chat_id": req.chat_id,
                    "reply": reply_text,
                    "sources": sources,
                    "ticket": ticket,
                },
            )

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            },
        )

    @app.get("/api/tickets")
    def api_tickets(
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Return only the authenticated customer's own tickets (A8, T10)."""
        _, session = _require_customer_session(app, authorization)
        desk_obj = _get_or_init_desk(app)
        return {"tickets": desk_obj.for_customer(session["customer_id"])}

    # --- Bonus Feature 14: Password-Protected Staff Web API (ST1-ST7) ---

    @app.post("/api/staff/login")
    def api_staff_login(req: StaffLoginRequest) -> dict[str, str]:
        """Authenticate staff using configured STAFF_PASSWORD and issue a staff token (ST1)."""
        configured = app.state.staff_password
        if not configured:
            raise HTTPException(
                status_code=503,
                detail="Staff login is not configured. Set STAFF_PASSWORD in backend settings.",
            )

        now = time.time()
        window_start = now - 600.0
        attempts = [t for t in app.state.staff_failed_logins if t >= window_start]
        app.state.staff_failed_logins = attempts
        if len(attempts) >= 5:
            log_event(
                app.state.log_path,
                "staff_login",
                level="WARNING",
                thread_id="-",
                ok=False,
                locked=True,
            )
            raise HTTPException(
                status_code=429,
                detail="Too many failed staff login attempts. Please try again in 10 minutes.",
            )

        if not secrets.compare_digest(req.password, configured):
            attempts.append(now)
            app.state.staff_failed_logins = attempts
            log_event(
                app.state.log_path,
                "staff_login",
                level="WARNING",
                thread_id="-",
                ok=False,
            )
            raise HTTPException(status_code=401, detail="Wrong staff password.")

        app.state.staff_failed_logins = []
        token = secrets.token_urlsafe(32)
        app.state.staff_sessions[token] = {"role": "staff"}
        log_event(
            app.state.log_path,
            "staff_login",
            level="INFO",
            thread_id="-",
            ok=True,
        )
        return {"token": token, "role": "staff"}

    @app.post("/api/staff/logout")
    def api_staff_logout(
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, bool]:
        """Invalidate the current staff session token (ST2)."""
        token, _ = _require_staff_session(app, authorization)
        app.state.staff_sessions.pop(token, None)
        return {"ok": True}

    @app.get("/api/staff/tickets")
    def api_staff_tickets(
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Return open tickets ordered overdue-first with SLA metadata (ST3)."""
        _require_staff_session(app, authorization)
        desk_obj = _get_or_init_desk(app)
        return {"tickets": desk_obj.open_tickets()}

    @app.get("/api/staff/tickets/{ticket_id}")
    def api_staff_ticket_detail(
        ticket_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """Return full staff details for a single ticket (ST4)."""
        _require_staff_session(app, authorization)
        desk_obj = _get_or_init_desk(app)
        ticket = desk_obj.get(ticket_id)
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        return ticket

    @app.post("/api/staff/tickets/{ticket_id}/reply")
    def api_staff_ticket_reply(
        ticket_id: str,
        req: StaffReplyRequest,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """Save a staff reply on a ticket and move it to waiting_on_customer (ST5)."""
        _require_staff_session(app, authorization)
        text = req.text.strip()
        if not text:
            raise HTTPException(status_code=400, detail="Reply text cannot be empty.")
        desk_obj = _get_or_init_desk(app)
        res = desk_obj.reply(ticket_id, text)
        if not res.get("ok"):
            status_code = 404 if "not found" in str(res.get("error", "")).lower() else 400
            raise HTTPException(status_code=status_code, detail=str(res.get("error", "Reply failed.")))
        log_event(
            app.state.log_path,
            "staff_reply",
            thread_id="-",
            ticket_id=ticket_id,
            text=text,
        )
        return desk_obj.get(ticket_id)

    @app.post("/api/staff/tickets/{ticket_id}/status")
    def api_staff_ticket_status(
        ticket_id: str,
        req: StaffStatusRequest,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """Update a ticket's status following T3 transition rules (ST5)."""
        _require_staff_session(app, authorization)
        desk_obj = _get_or_init_desk(app)
        res = desk_obj.set_status(ticket_id, req.status.strip())
        if not res.get("ok"):
            status_code = 404 if "not found" in str(res.get("error", "")).lower() else 400
            raise HTTPException(
                status_code=status_code,
                detail=str(res.get("error", "Status update failed.")),
            )
        log_event(
            app.state.log_path,
            "staff_status",
            thread_id="-",
            ticket_id=ticket_id,
            status=req.status.strip(),
        )
        return desk_obj.get(ticket_id)

    @app.post("/api/staff/tickets/{ticket_id}/approve")
    def api_staff_ticket_approve(
        ticket_id: str,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """Approve a refund ticket via Store.issue_refund and resolve it (ST6)."""
        _require_staff_session(app, authorization)
        desk_obj = _get_or_init_desk(app)
        res = approve_refund_ticket(desk_obj, app.state.store, ticket_id)
        if not res.get("ok"):
            status_code = 404 if "not found" in str(res.get("error", "")).lower() else 400
            raise HTTPException(
                status_code=status_code,
                detail=str(res.get("error", "Refund approval failed.")),
            )
        log_event(
            app.state.log_path,
            "approval",
            thread_id="-",
            tool="approve_refund_ticket",
            ticket_id=ticket_id,
            decision="approve",
            refund_id=res.get("refund_id"),
            amount=res.get("amount"),
        )
        return {
            "ok": True,
            "refund_id": res["refund_id"],
            "amount": res["amount"],
            "ticket": desk_obj.get(ticket_id),
        }

    @app.post("/api/staff/tickets/{ticket_id}/reject")
    def api_staff_ticket_reject(
        ticket_id: str,
        req: StaffRejectRequest,
        authorization: Annotated[str | None, Header()] = None,
    ) -> dict[str, Any]:
        """Reject a refund ticket with a reason and resolve it (ST6)."""
        _require_staff_session(app, authorization)
        reason = req.reason.strip()
        if not reason:
            raise HTTPException(status_code=400, detail="Rejection reason cannot be empty.")
        desk_obj = _get_or_init_desk(app)
        res = reject_refund_ticket(desk_obj, ticket_id, reason)
        if not res.get("ok"):
            status_code = 404 if "not found" in str(res.get("error", "")).lower() else 400
            raise HTTPException(
                status_code=status_code,
                detail=str(res.get("error", "Refund rejection failed.")),
            )
        log_event(
            app.state.log_path,
            "approval",
            thread_id="-",
            tool="reject_refund_ticket",
            ticket_id=ticket_id,
            decision="reject",
            reason=reason,
        )
        return {
            "ok": True,
            "ticket": desk_obj.get(ticket_id),
        }

    return app


app = create_app()
