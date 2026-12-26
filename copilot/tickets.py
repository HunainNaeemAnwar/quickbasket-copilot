"""Customer ticket desk, handover detection, and refund ticket review (Feature 6, T1-T13)."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id
from copilot.triage import _LEGAL_PUBLIC_RE, _SAFETY_WORDS_RE

REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES: tuple[str, ...] = (
    "open",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
)

MOVES: dict[str, set[str]] = {
    "open": {"in_progress", "waiting_on_customer", "resolved"},
    "in_progress": {"waiting_on_customer", "resolved"},
    "waiting_on_customer": {"in_progress", "resolved"},
    "resolved": {"closed", "in_progress"},
    "closed": set(),
}

_PRIORITY_RANK: dict[str, int] = {
    "low": 0,
    "normal": 1,
    "high": 2,
    "urgent": 3,
}

_SORT_RANK: dict[str, int] = {
    "urgent": 0,
    "high": 1,
    "normal": 2,
    "low": 3,
}

SLA_HOURS: dict[str, int] = {
    "urgent": 1,
    "high": 4,
    "normal": 24,
    "low": 48,
}

_HUMAN_PHRASES: tuple[str, ...] = (
    "human",
    "real person",
    "talk to someone",
    "talk to a person",
    "customer care",
    "manager",
    "agent se baat",
    "insaan se baat",
    "kisi se baat",
    "banday se baat",
)

_HUMAN_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(p).replace(r"\ ", r"\s+") for p in _HUMAN_PHRASES) + r")\b",
    re.IGNORECASE,
)


def _utc_now() -> str:
    """Return an ISO-8601 UTC timestamp with microsecond precision."""
    return datetime.now(timezone.utc).isoformat()


def _parse_utc(ts: str) -> datetime:
    """Parse an ISO-8601 timestamp string into an aware UTC datetime."""
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def compute_sla_info(
    created_at: str,
    priority: str,
    status: str,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Compute SLA target hours, due timestamp, and overdue status for a ticket."""
    clean_priority = (priority or "normal").strip().lower()
    sla_hours = SLA_HOURS.get(clean_priority, SLA_HOURS["normal"])
    created_dt = _parse_utc(created_at)
    due_dt = created_dt + timedelta(hours=sla_hours)

    if status in ("resolved", "closed"):
        is_overdue = False
    else:
        current_now = now if now is not None else datetime.now(timezone.utc)
        if current_now.tzinfo is None:
            current_now = current_now.replace(tzinfo=timezone.utc)
        is_overdue = current_now > due_dt

    return {
        "sla_hours": sla_hours,
        "sla_due_at": due_dt.isoformat(),
        "is_overdue": is_overdue,
    }


def _higher_priority(first: str, second: str | None) -> str:
    """Return the higher of two valid priority strings."""
    if not second:
        return first
    clean = second.strip().lower()
    if clean not in _PRIORITY_RANK:
        return first
    return clean if _PRIORITY_RANK[clean] > _PRIORITY_RANK[first] else first


def detect_handover(text: str) -> str | None:
    """Detect handover reason in strict T4/T5 order: safety -> legal -> asked_for_human -> None."""
    if not isinstance(text, str) or not text.strip():
        return None
    if _SAFETY_WORDS_RE.search(text):
        return "safety"
    if _LEGAL_PUBLIC_RE.search(text):
        return "legal"
    if _HUMAN_RE.search(text):
        return "asked_for_human"
    return None


class TicketDesk:
    """SQLite-backed support ticket desk for QuickBasket Phase 2 (T1-T11)."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        """Initialize the SQLite ticket database and ensure schema exists."""
        self._db_path = str(db_path)
        self._mem_conn: sqlite3.Connection | None = None
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        """Return a SQLite connection (persistent for :memory:, per-call for files)."""
        if self._db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
            return self._mem_conn
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_if_file(self, conn: sqlite3.Connection) -> None:
        """Close file-backed connections after use; keep :memory: open."""
        if self._db_path != ":memory:":
            conn.close()

    def _init_schema(self) -> None:
        """Create the tickets table if it does not exist."""
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tickets (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL UNIQUE,
                    customer_id TEXT NOT NULL,
                    order_id TEXT,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    status TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    chat_summary TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    staff_reply TEXT NOT NULL,
                    internal_note TEXT NOT NULL,
                    refund_sku TEXT,
                    refund_amount INTEGER,
                    refund_reason TEXT
                )
                """
            )
            conn.commit()
        finally:
            self._close_if_file(conn)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row, now: datetime | None = None) -> dict[str, Any]:
        """Convert a SQLite row into the canonical T2 ticket dictionary with SLA metadata."""
        refund: dict[str, Any] | None = None
        if row["refund_sku"] is not None:
            refund = {
                "sku": row["refund_sku"],
                "amount": int(row["refund_amount"] or 0),
                "refund_reason": row["refund_reason"] or "",
            }
        sla = compute_sla_info(
            row["created_at"],
            row["priority"],
            row["status"],
            now=now,
        )
        return {
            "ticket_id": row["ticket_id"],
            "customer_id": row["customer_id"],
            "order_id": row["order_id"],
            "category": row["category"],
            "priority": row["priority"],
            "status": row["status"],
            "reason": row["reason"],
            "summary": row["summary"],
            "chat_summary": row["chat_summary"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "staff_reply": row["staff_reply"],
            "internal_note": row["internal_note"],
            "refund": refund,
            **sla,
        }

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
        """Create a ticket or append to an existing open ticket (T2, T4, T7)."""
        clean_reason = reason.strip().lower() if isinstance(reason, str) else ""
        if clean_reason not in REASONS:
            return {"ok": False, "error": f"Invalid ticket reason: {reason!r}."}

        clean_customer = customer_id.strip() if isinstance(customer_id, str) else ""
        if not clean_customer:
            return {"ok": False, "error": "customer_id is required."}

        clean_summary = " ".join(summary.split()) if isinstance(summary, str) else ""
        if not clean_summary:
            return {"ok": False, "error": "Ticket summary cannot be empty."}
        clean_summary = mask_pii(clean_summary)[:200]

        clean_category = (category or "other").strip().lower()
        final_priority = _higher_priority(REASONS[clean_reason], priority)
        norm_order = normalize_order_id(order_id) if order_id else None
        masked_chat = mask_pii(chat_summary)[:500] if chat_summary else ""
        now = _utc_now()

        refund_sku = str(refund["sku"]).upper() if refund and refund.get("sku") else None
        refund_amount = int(refund["amount"]) if refund and refund.get("amount") is not None else None
        refund_reason = str(refund.get("refund_reason", "")) if refund else None

        conn = self._connect()
        try:
            if norm_order is not None:
                existing_row = conn.execute(
                    """
                    SELECT ticket_id, status, priority, internal_note
                    FROM tickets
                    WHERE customer_id = ? AND order_id = ? AND status NOT IN ('resolved', 'closed')
                    ORDER BY seq ASC
                    LIMIT 1
                    """,
                    (clean_customer, norm_order),
                ).fetchone()
            else:
                existing_row = conn.execute(
                    """
                    SELECT ticket_id, status, priority, internal_note
                    FROM tickets
                    WHERE customer_id = ? AND order_id IS NULL AND reason = ?
                      AND status NOT IN ('resolved', 'closed')
                    ORDER BY seq ASC
                    LIMIT 1
                    """,
                    (clean_customer, clean_reason),
                ).fetchone()

            if existing_row is not None:
                prev_note = existing_row["internal_note"] or ""
                note_line = f"[{now}] {clean_summary}"
                new_note = f"{prev_note}\n{note_line}".strip()
                merged_priority = _higher_priority(existing_row["priority"], final_priority)
                conn.execute(
                    """
                    UPDATE tickets
                    SET internal_note = ?, priority = ?, updated_at = ?
                    WHERE ticket_id = ?
                    """,
                    (new_note, merged_priority, now, existing_row["ticket_id"]),
                )
                conn.commit()
                return {
                    "ok": True,
                    "ticket_id": existing_row["ticket_id"],
                    "status": existing_row["status"],
                    "existing": True,
                }

            next_seq_row = conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 AS next_seq FROM tickets").fetchone()
            next_num = int(next_seq_row["next_seq"])
            ticket_id = f"T-{next_num:04d}"

            conn.execute(
                """
                INSERT INTO tickets (
                    ticket_id, customer_id, order_id, category, priority, status,
                    reason, summary, chat_summary, created_at, updated_at,
                    staff_reply, internal_note, refund_sku, refund_amount, refund_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    clean_customer,
                    norm_order,
                    clean_category,
                    final_priority,
                    "open",
                    clean_reason,
                    clean_summary,
                    masked_chat,
                    now,
                    now,
                    "",
                    "",
                    refund_sku,
                    refund_amount,
                    refund_reason,
                ),
            )
            conn.commit()
            return {
                "ok": True,
                "ticket_id": ticket_id,
                "status": "open",
                "existing": False,
            }
        finally:
            self._close_if_file(conn)

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        """Return all T2 fields for a ticket ID, or None if not found."""
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM tickets WHERE ticket_id = ?",
                (ticket_id.strip().upper(),),
            ).fetchone()
            return self._row_to_dict(row) if row is not None else None
        finally:
            self._close_if_file(conn)

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        """Return only public T10 fields for the given customer's tickets."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT ticket_id, status, summary, order_id, staff_reply
                FROM tickets
                WHERE customer_id = ?
                ORDER BY seq ASC
                """,
                (customer_id.strip(),),
            ).fetchall()
            return [
                {
                    "ticket_id": row["ticket_id"],
                    "status": row["status"],
                    "summary": row["summary"],
                    "order_id": row["order_id"],
                    "staff_reply": row["staff_reply"],
                }
                for row in rows
            ]
        finally:
            self._close_if_file(conn)

    def open_tickets(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Return non-resolved/closed tickets sorted overdue-first, then priority, then oldest."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT * FROM tickets
                WHERE status NOT IN ('resolved', 'closed')
                ORDER BY seq ASC
                """
            ).fetchall()
            ref_now = now if now is not None else datetime.now(timezone.utc)
            items = [(row["seq"], self._row_to_dict(row, now=ref_now)) for row in rows]
            items.sort(
                key=lambda pair: (
                    not pair[1]["is_overdue"],
                    _SORT_RANK.get(pair[1]["priority"], 3),
                    pair[1]["created_at"],
                    pair[0],
                )
            )
            return [ticket for _, ticket in items]
        finally:
            self._close_if_file(conn)

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        """Update ticket status if allowed by the T3 state machine."""
        target = status.strip().lower() if isinstance(status, str) else ""
        if target not in STATUSES:
            return {"ok": False, "error": f"Invalid status: {status!r}."}

        tid = ticket_id.strip().upper()
        conn = self._connect()
        try:
            row = conn.execute("SELECT status FROM tickets WHERE ticket_id = ?", (tid,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket {tid} not found."}
            current = row["status"]
            if target not in MOVES.get(current, set()):
                return {
                    "ok": False,
                    "error": f"Cannot move ticket {tid} from {current!r} to {target!r}.",
                }
            conn.execute(
                "UPDATE tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
                (target, _utc_now(), tid),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close_if_file(conn)

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Save staff reply and set ticket status to waiting_on_customer (T11)."""
        tid = ticket_id.strip().upper()
        clean_reply = text.strip() if isinstance(text, str) else ""
        if not clean_reply:
            return {"ok": False, "error": "Reply text cannot be empty."}
        conn = self._connect()
        try:
            row = conn.execute("SELECT status FROM tickets WHERE ticket_id = ?", (tid,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket {tid} not found."}
            conn.execute(
                """
                UPDATE tickets
                SET staff_reply = ?, status = 'waiting_on_customer', updated_at = ?
                WHERE ticket_id = ?
                """,
                (clean_reply, _utc_now(), tid),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close_if_file(conn)

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        """Append an internal staff note to the ticket (T11)."""
        tid = ticket_id.strip().upper()
        clean_note = text.strip() if isinstance(text, str) else ""
        if not clean_note:
            return {"ok": False, "error": "Note text cannot be empty."}
        conn = self._connect()
        try:
            row = conn.execute("SELECT internal_note FROM tickets WHERE ticket_id = ?", (tid,)).fetchone()
            if row is None:
                return {"ok": False, "error": f"Ticket {tid} not found."}
            prev = row["internal_note"] or ""
            updated_note = f"{prev}\n{clean_note}".strip()
            conn.execute(
                "UPDATE tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
                (updated_note, _utc_now(), tid),
            )
            conn.commit()
            return {"ok": True}
        finally:
            self._close_if_file(conn)


def approve_refund_ticket(desk: TicketDesk, store: Store, ticket_id: str) -> dict[str, Any]:
    """Re-check all refund rules (R7-R14) and issue refund if eligible, then resolve ticket."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket {ticket_id} not found."}
    if ticket["status"] in ("resolved", "closed"):
        return {"ok": False, "error": f"Ticket {ticket['ticket_id']} is already {ticket['status']}."}
    refund = ticket.get("refund")
    if not refund or not ticket.get("order_id"):
        return {"ok": False, "error": f"Ticket {ticket['ticket_id']} is not a refund ticket."}

    issued = store.issue_refund(
        ticket["order_id"],
        refund["sku"],
        refund["refund_reason"],
    )
    if not issued.get("ok"):
        return {"ok": False, "error": str(issued.get("error", "Refund not eligible."))}

    desk.reply(
        ticket["ticket_id"],
        f"Your refund {issued['refund_id']} for Rs {issued['amount']} has been approved.",
    )
    desk.set_status(ticket["ticket_id"], "resolved")
    return {
        "ok": True,
        "refund_id": issued["refund_id"],
        "amount": issued["amount"],
    }


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    """Record rejection reason in staff_reply and mark the refund ticket resolved."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket {ticket_id} not found."}
    clean_reason = reason.strip() if isinstance(reason, str) else ""
    if not clean_reason:
        return {"ok": False, "error": "Rejection reason is required."}
    desk.reply(ticket["ticket_id"], clean_reason)
    res = desk.set_status(ticket["ticket_id"], "resolved")
    if not res.get("ok"):
        return res
    return {"ok": True}
