"""Plain-Python store data, refund rules, and ticket management for QuickBasket."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"^#?\s*qb[-\s]?(\d{4})$", re.IGNORECASE)

_ALLOWED_REASON_CATEGORIES: dict[str, set[str]] = {
    "damaged": {"fresh", "grocery", "household", "electronics"},
    "wrong_item": {"fresh", "grocery", "household", "electronics"},
    "missing": {"fresh", "grocery", "household", "electronics"},
    "expired": {"fresh", "grocery"},
    "not_working": {"electronics"},
    "changed_mind": {"grocery", "household"},
}

_ALLOWED_TICKET_CATEGORIES: set[str] = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}

_ALLOWED_TICKET_PRIORITIES: set[str] = {"low", "normal", "high", "urgent"}


def _normalize_reason(reason: str) -> str | None:
    """Normalize refund reason (case, spaces, dashes) or return None if invalid."""
    if not isinstance(reason, str):
        return None
    cleaned = re.sub(r"[\s-]+", "_", reason.strip().lower())
    return cleaned if cleaned in _ALLOWED_REASON_CATEGORIES else None


def normalize_order_id(text: str) -> str | None:
    """Normalize an order ID string (e.g. '#qb 1001') to 'QB-1001', or None if invalid."""
    if not isinstance(text, str):
        return None
    match = _ORDER_ID_RE.match(text.strip())
    if not match:
        return None
    return f"QB-{match.group(1)}"


def _mask_phone(phone: str) -> str:
    """Mask a phone number to show only the first 4 and last 2 digits (e.g. 0300-*****67)."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) >= 6:
        return f"{digits[:4]}-*****{digits[-2:]}"
    return mask_pii(phone)


class Store:
    """QuickBasket store backed by read-only JSON catalog/order files and optional SQLite persistence."""

    def __init__(
        self,
        data_dir: str | Path = "data",
        today: str | None = None,
        db_path: str | Path | None = None,
    ) -> None:
        """Load orders and products from data_dir and optionally load/save refunds and tickets in SQLite."""
        base = Path(data_dir)
        orders_raw: list[dict[str, Any]] = json.loads(
            (base / "orders.json").read_text(encoding="utf-8")
        )
        products_raw: list[dict[str, Any]] = json.loads(
            (base / "products.json").read_text(encoding="utf-8")
        )

        self._today = date.fromisoformat(today if today is not None else store_today())
        self._products: list[dict[str, Any]] = list(products_raw)
        self._products_by_sku: dict[str, dict[str, Any]] = {
            str(p["sku"]).upper(): p for p in products_raw
        }
        self._orders_by_id: dict[str, dict[str, Any]] = {
            str(o["order_id"]).upper(): o for o in orders_raw
        }
        self._refunds: list[dict[str, Any]] = []
        self._refunded_lines: set[tuple[str, str]] = set()
        self._tickets: list[dict[str, Any]] = []
        self._db_path: str | None = str(db_path) if db_path is not None else None
        self._conn: sqlite3.Connection | None = None
        if self._db_path is not None:
            self._init_db()

    def _connect(self) -> sqlite3.Connection:
        """Return a SQLite connection (reusing persistent connection for :memory:)."""
        assert self._db_path is not None
        if self._db_path == ":memory:":
            if self._conn is None:
                self._conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
            return self._conn
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        """Initialize SQLite tables for Store refunds/tickets and load existing rows."""
        assert self._db_path is not None
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS store_refunds (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    refund_id TEXT NOT NULL UNIQUE,
                    order_id TEXT NOT NULL,
                    sku TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    amount INTEGER NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS store_tickets (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL UNIQUE,
                    summary TEXT NOT NULL,
                    category TEXT NOT NULL,
                    priority TEXT NOT NULL,
                    order_id TEXT
                )
                """
            )
            conn.commit()
            for row in conn.execute(
                "SELECT refund_id, order_id, sku, reason, amount FROM store_refunds ORDER BY seq ASC"
            ):
                record = {
                    "refund_id": row["refund_id"],
                    "order_id": row["order_id"],
                    "sku": row["sku"],
                    "reason": row["reason"],
                    "amount": int(row["amount"]),
                }
                self._refunds.append(record)
                self._refunded_lines.add((record["order_id"], str(record["sku"]).upper()))

            for row in conn.execute(
                "SELECT ticket_id, summary, category, priority, order_id FROM store_tickets ORDER BY seq ASC"
            ):
                self._tickets.append(
                    {
                        "ticket_id": row["ticket_id"],
                        "summary": row["summary"],
                        "category": row["category"],
                        "priority": row["priority"],
                        "order_id": row["order_id"],
                    }
                )
        finally:
            if self._db_path != ":memory:":
                conn.close()

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order by ID (any R1 format), masking phone and note PII."""
        norm_id = normalize_order_id(order_id)
        if norm_id is None:
            return None
        raw = self._orders_by_id.get(norm_id)
        if raw is None:
            return None

        enriched_items: list[dict[str, Any]] = []
        for item in raw.get("items", []):
            sku = str(item["sku"])
            product = self._products_by_sku.get(sku.upper(), {})
            qty = int(item["qty"])
            price = int(item["price"])
            enriched_items.append(
                {
                    "sku": sku,
                    "name": product.get("name", sku),
                    "category": product.get("category", "unknown"),
                    "qty": qty,
                    "price": price,
                    "line_total": qty * price,
                }
            )

        return {
            "order_id": raw["order_id"],
            "customer_name": raw["customer_name"],
            "phone": _mask_phone(str(raw.get("phone", ""))),
            "area": raw["area"],
            "note": mask_pii(str(raw.get("note", ""))),
            "status": raw["status"],
            "placed_on": raw["placed_on"],
            "delivered_on": raw.get("delivered_on"),
            "items": enriched_items,
            "delivery_fee": int(raw["delivery_fee"]),
            "total": int(raw["total"]),
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Search products by partial name or SKU (case-insensitive, max 5 results)."""
        if not isinstance(query, str):
            return []
        needle = query.strip().lower()
        if not needle:
            return []

        matches: list[dict[str, Any]] = []
        for product in self._products:
            name = str(product["name"]).lower()
            sku = str(product["sku"]).lower()
            if needle in name or needle in sku:
                matches.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "category": product["category"],
                        "price": int(product["price"]),
                        "in_stock": bool(product["in_stock"]),
                    }
                )
                if len(matches) >= 5:
                    break
        return matches

    def _evaluate_refund(
        self, order_id: str, sku: str, reason: str
    ) -> dict[str, Any]:
        """Evaluate all R7-R13 refund rules and return check result plus normalized fields."""
        norm_id = normalize_order_id(order_id)
        if norm_id is None or norm_id not in self._orders_by_id:
            return {"eligible": False, "amount": 0, "message": "Order not found."}

        raw_order = self._orders_by_id[norm_id]
        if raw_order.get("status") != "delivered":
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Order {norm_id} is not delivered (status: {raw_order.get('status')}).",
            }

        sku_clean = sku.strip().upper() if isinstance(sku, str) else ""
        matched_item = next(
            (i for i in raw_order.get("items", []) if str(i["sku"]).upper() == sku_clean),
            None,
        )
        if matched_item is None:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"SKU {sku} is not in order {norm_id}.",
            }

        norm_reason = _normalize_reason(reason)
        if norm_reason is None:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Invalid refund reason: {reason!r}.",
            }

        product = self._products_by_sku.get(sku_clean, {})
        category = str(product.get("category", "unknown")).lower()
        if category not in _ALLOWED_REASON_CATEGORIES[norm_reason]:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Reason '{norm_reason}' is not allowed for category '{category}'.",
            }

        delivered_on_raw = raw_order.get("delivered_on")
        if not delivered_on_raw:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Order {norm_id} has no delivery date.",
            }
        days_since_delivery = (self._today - date.fromisoformat(str(delivered_on_raw))).days
        max_days = 1 if category == "fresh" else 7
        if days_since_delivery < 0 or days_since_delivery > max_days:
            return {
                "eligible": False,
                "amount": 0,
                "message": (
                    f"Refund window expired for {category} item "
                    f"({days_since_delivery} days since delivery; limit is {max_days})."
                ),
            }

        if (norm_id, sku_clean) in self._refunded_lines:
            return {
                "eligible": False,
                "amount": 0,
                "message": f"Item {matched_item['sku']} on order {norm_id} has already been refunded.",
            }

        amount = int(matched_item["qty"]) * int(matched_item["price"])
        return {
            "eligible": True,
            "amount": amount,
            "message": f"Eligible for refund of Rs {amount}.",
            "_order_id": norm_id,
            "_sku": str(matched_item["sku"]),
            "_reason": norm_reason,
        }

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check whether an item line on an order is eligible for refund (R7-R13)."""
        result = self._evaluate_refund(order_id, sku, reason)
        return {
            "eligible": result["eligible"],
            "amount": result["amount"],
            "message": result["message"],
        }

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Re-check all refund rules (R14) and issue a refund if eligible."""
        result = self._evaluate_refund(order_id, sku, reason)
        if not result["eligible"]:
            return {"ok": False, "error": result["message"]}

        norm_id = result["_order_id"]
        canonical_sku = result["_sku"]
        norm_reason = result["_reason"]
        amount = result["amount"]

        self._refunded_lines.add((norm_id, canonical_sku.upper()))
        refund_id = f"RF-{len(self._refunds) + 1:04d}"
        record = {
            "refund_id": refund_id,
            "order_id": norm_id,
            "sku": canonical_sku,
            "reason": norm_reason,
            "amount": amount,
        }
        self._refunds.append(record)
        if self._db_path is not None:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO store_refunds (refund_id, order_id, sku, reason, amount) VALUES (?, ?, ?, ?, ?)",
                    (refund_id, norm_id, canonical_sku, norm_reason, amount),
                )
                conn.commit()
            finally:
                if self._db_path != ":memory:":
                    conn.close()
        return {"ok": True, "refund_id": refund_id, "amount": amount}

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return a copy of all refunds issued in this store."""
        return [dict(r) for r in self._refunds]

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Validate and create a support ticket (R15-R17)."""
        clean_summary = summary.strip() if isinstance(summary, str) else ""
        if not clean_summary or len(clean_summary) > 200:
            return {
                "ok": False,
                "error": "Ticket summary must be between 1 and 200 characters.",
            }

        clean_category = category.strip().lower() if isinstance(category, str) else ""
        if clean_category not in _ALLOWED_TICKET_CATEGORIES:
            return {
                "ok": False,
                "error": f"Invalid ticket category: {category!r}.",
            }

        clean_priority = priority.strip().lower() if isinstance(priority, str) else ""
        if clean_priority not in _ALLOWED_TICKET_PRIORITIES:
            return {
                "ok": False,
                "error": f"Invalid ticket priority: {priority!r}.",
            }

        norm_order_id: str | None = None
        if order_id is not None and str(order_id).strip() != "":
            norm_order_id = normalize_order_id(str(order_id))
            if norm_order_id is None or norm_order_id not in self._orders_by_id:
                return {
                    "ok": False,
                    "error": f"Order {order_id!r} not found.",
                }

        ticket_id = f"T-{len(self._tickets) + 1:04d}"
        record = {
            "ticket_id": ticket_id,
            "summary": clean_summary,
            "category": clean_category,
            "priority": clean_priority,
            "order_id": norm_order_id,
        }
        self._tickets.append(record)
        if self._db_path is not None:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO store_tickets (ticket_id, summary, category, priority, order_id) VALUES (?, ?, ?, ?, ?)",
                    (ticket_id, clean_summary, clean_category, clean_priority, norm_order_id),
                )
                conn.commit()
            finally:
                if self._db_path != ":memory:":
                    conn.close()
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return a copy of all tickets created in this store."""
        return [dict(t) for t in self._tickets]
