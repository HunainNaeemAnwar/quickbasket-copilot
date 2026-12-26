"""Offline tests for Feature 6: tickets, handover detection, SQLite desk, and staff CLI."""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from copilot.cli import main as cli_main
from copilot.logs import filter_logs
from copilot.store import Store
from copilot.tickets import (
    MOVES,
    REASONS,
    SLA_HOURS,
    STATUSES,
    TicketDesk,
    approve_refund_ticket,
    compute_sla_info,
    detect_handover,
    reject_refund_ticket,
)


def test_T1_T2_ticket_desk_persists_all_fields_in_sqlite(tmp_path: Path) -> None:
    """Verify TicketDesk saves and reloads all T2 fields (including masked chat_summary and refund) in SQLite."""
    db_file = tmp_path / "db" / "tickets.db"
    desk_1 = TicketDesk(db_path=db_file)

    created = desk_1.create(
        customer_id="C-101",
        reason="refund_review",
        summary="Refund review for E-301 on QB-1003",
        category="refund",
        order_id="QB-1003",
        chat_summary="Call 0300-1234567 and email ali@example.com " + ("x" * 600),
        refund={"sku": "E-301", "amount": 2500, "refund_reason": "not_working"},
    )
    assert created == {
        "ok": True,
        "ticket_id": "T-0001",
        "status": "open",
        "existing": False,
    }

    desk_2 = TicketDesk(db_path=db_file)
    ticket = desk_2.get("T-0001")
    assert ticket is not None
    assert ticket["ticket_id"] == "T-0001"
    assert ticket["customer_id"] == "C-101"
    assert ticket["order_id"] == "QB-1003"
    assert ticket["category"] == "refund"
    assert ticket["priority"] == "high"
    assert ticket["status"] == "open"
    assert ticket["reason"] == "refund_review"
    assert ticket["summary"] == "Refund review for E-301 on QB-1003"
    assert "[PHONE]" in ticket["chat_summary"]
    assert "[EMAIL]" in ticket["chat_summary"]
    assert "0300-1234567" not in ticket["chat_summary"]
    assert len(ticket["chat_summary"]) <= 500
    assert ticket["created_at"]
    assert ticket["updated_at"]
    assert ticket["staff_reply"] == ""
    assert ticket["internal_note"] == ""
    assert ticket["refund"] == {"sku": "E-301", "amount": 2500, "refund_reason": "not_working"}
    assert desk_2.get("T-9999") is None


def test_T3_ticket_status_valid_and_invalid_moves() -> None:
    """Verify STATUSES and MOVES state machine allows valid transitions and rejects invalid ones."""
    assert set(STATUSES) == {"open", "in_progress", "waiting_on_customer", "resolved", "closed"}
    assert MOVES["closed"] == set()

    desk = TicketDesk(":memory:")
    t1 = desk.create("C-101", "not_found", "Need help with promo")
    tid = t1["ticket_id"]

    assert desk.set_status(tid, "closed")["ok"] is False
    assert desk.set_status(tid, "in_progress")["ok"] is True
    assert desk.set_status(tid, "waiting_on_customer")["ok"] is True
    assert desk.set_status(tid, "resolved")["ok"] is True
    assert desk.set_status(tid, "in_progress")["ok"] is True
    assert desk.set_status(tid, "resolved")["ok"] is True
    assert desk.set_status(tid, "closed")["ok"] is True
    assert desk.set_status(tid, "open")["ok"] is False


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("The kettle gave a shock and smoke came out", "safety"),
        ("Is heater se AAG nikal rahi hai", "safety"),
        ("I will send a legal notice through my wakeel", "legal"),
        ("Posting this on Facebook and TikTok", "legal"),
        ("I want to talk to a   HUMAN please", "asked_for_human"),
        ("Can I speak to a real person or manager?", "asked_for_human"),
        ("Mujhe agent se baat karni hai", "asked_for_human"),
        ("Kisi se baat karwa dein", "asked_for_human"),
        ("Banday se baat karni hai", "asked_for_human"),
        ("Where is my order QB-1001?", None),
    ],
)
def test_T4_T5_detect_handover_order_and_phrases(message: str, expected: str | None) -> None:
    """Verify detect_handover checks safety -> legal -> asked_for_human -> None."""
    assert detect_handover(message) == expected


def test_T4_ticket_priority_takes_higher_of_reason_and_given() -> None:
    """Verify priority is max(REASONS[reason], given priority)."""
    assert REASONS["safety"] == "urgent"
    assert REASONS["not_found"] == "normal"

    desk = TicketDesk(":memory:")
    t1 = desk.create("C-101", "safety", "Kettle sparked", priority="normal")
    t2 = desk.create("C-101", "not_found", "Bulk discount?", priority="high")

    assert desk.get(t1["ticket_id"])["priority"] == "urgent"
    assert desk.get(t2["ticket_id"])["priority"] == "high"


def test_T7_duplicate_open_ticket_adds_note_and_returns_existing() -> None:
    """Verify duplicate open ticket per order (or reason without order) appends note and reuses ID."""
    desk = TicketDesk(":memory:")
    first = desk.create("C-101", "not_found", "Question about QB-1001", order_id="QB-1001")
    second = desk.create("C-101", "asked_for_human", "Still waiting on QB-1001", order_id="QB-1001")

    assert first["existing"] is False
    assert second["existing"] is True
    assert second["ticket_id"] == first["ticket_id"]
    assert "Still waiting on QB-1001" in desk.get(first["ticket_id"])["internal_note"]

    # Without order_id: deduplicate by same reason
    r1 = desk.create("C-101", "asked_for_human", "Talk to someone")
    r2 = desk.create("C-101", "asked_for_human", "Need a manager now")
    assert r1["existing"] is False
    assert r2["existing"] is True
    assert r2["ticket_id"] == r1["ticket_id"]

    # Once resolved, a new ticket is created
    assert desk.set_status(first["ticket_id"], "resolved")["ok"] is True
    third = desk.create("C-101", "not_found", "New issue on QB-1001", order_id="QB-1001")
    assert third["existing"] is False
    assert third["ticket_id"] != first["ticket_id"]


def test_T10_for_customer_hides_internal_note_and_other_customers() -> None:
    """Verify for_customer returns only the customer's tickets and only the 5 public T10 fields."""
    desk = TicketDesk(":memory:")
    t1 = desk.create("C-101", "not_found", "My issue", order_id="QB-1001")
    desk.add_note(t1["ticket_id"], "SECRET INTERNAL STAFF NOTE")
    desk.reply(t1["ticket_id"], "We are checking this.")
    desk.create("C-102", "legal", "Other customer issue")

    rows = desk.for_customer("C-101")
    assert len(rows) == 1
    assert set(rows[0].keys()) == {"ticket_id", "status", "summary", "order_id", "staff_reply"}
    assert rows[0]["ticket_id"] == t1["ticket_id"]
    assert rows[0]["status"] == "waiting_on_customer"
    assert rows[0]["staff_reply"] == "We are checking this."


def test_T11_open_tickets_sorted_urgent_first_then_oldest() -> None:
    """Verify open_tickets excludes resolved/closed and sorts urgent -> high -> normal -> low, oldest first."""
    desk = TicketDesk(":memory:")
    t_norm_1 = desk.create("C-101", "not_found", "Normal 1")
    time.sleep(0.01)
    t_norm_2 = desk.create("C-102", "asked_for_human", "Normal 2")
    t_high = desk.create("C-101", "legal", "High 1")
    t_urg = desk.create("C-102", "safety", "Urgent 1")
    t_done = desk.create("C-103", "not_found", "Resolved ticket")
    desk.set_status(t_done["ticket_id"], "resolved")

    open_list = desk.open_tickets()
    assert [t["ticket_id"] for t in open_list] == [
        t_urg["ticket_id"],
        t_high["ticket_id"],
        t_norm_1["ticket_id"],
        t_norm_2["ticket_id"],
    ]


def test_T11_reply_sets_waiting_on_customer_and_add_note() -> None:
    """Verify reply updates status to waiting_on_customer and add_note appends internal notes."""
    desk = TicketDesk(":memory:")
    t = desk.create("C-101", "not_found", "Need delivery update")
    assert desk.reply(t["ticket_id"], "Your rider is on the way")["ok"] is True
    assert desk.add_note(t["ticket_id"], "Checked with dispatch")["ok"] is True

    full = desk.get(t["ticket_id"])
    assert full["status"] == "waiting_on_customer"
    assert full["staff_reply"] == "Your rider is on the way"
    assert "Checked with dispatch" in full["internal_note"]


def test_T11_R14_approve_refund_ticket_pays_and_resolves() -> None:
    """Verify approve_refund_ticket runs store.issue_refund, pays, and resolves the ticket."""
    store = Store(data_dir="data", today="2026-12-21")
    desk = TicketDesk(":memory:")
    created = desk.create(
        customer_id="C-101",
        reason="refund_review",
        summary="Refund review for E-401 on QB-1003",
        category="refund",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    res = approve_refund_ticket(desk, store, created["ticket_id"])
    assert res["ok"] is True
    assert res["refund_id"] == "RF-0001"
    assert res["amount"] == 6500
    assert desk.get(created["ticket_id"])["status"] == "resolved"
    assert len(store.list_refunds()) == 1


def test_T11_R14_approve_refund_ticket_rechecks_rules_and_blocks_if_ineligible() -> None:
    """Verify approve_refund_ticket re-checks R7-R14 and refuses without paying if already refunded."""
    store = Store(data_dir="data", today="2026-12-21")
    desk = TicketDesk(":memory:")
    # Pre-refund the same line so R13 triggers
    assert store.issue_refund("QB-1003", "E-401", "not_working")["ok"] is True

    created = desk.create(
        customer_id="C-101",
        reason="refund_review",
        summary="Duplicate refund request for E-401",
        category="refund",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    res = approve_refund_ticket(desk, store, created["ticket_id"])
    assert res["ok"] is False
    assert "already been refunded" in res["error"].lower()
    assert len(store.list_refunds()) == 1
    assert desk.get(created["ticket_id"])["status"] == "open"


def test_T11_reject_refund_ticket_saves_reason_and_resolves() -> None:
    """Verify reject_refund_ticket records reason in staff_reply and marks ticket resolved."""
    desk = TicketDesk(":memory:")
    created = desk.create(
        customer_id="C-101",
        reason="refund_review",
        summary="Refund review for E-401",
        category="refund",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    res = reject_refund_ticket(desk, created["ticket_id"], "Item showed physical damage by customer.")
    assert res["ok"] is True
    ticket = desk.get(created["ticket_id"])
    assert ticket["status"] == "resolved"
    assert ticket["staff_reply"] == "Item showed physical damage by customer."


def test_T11_T12_cli_staff_commands_and_logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    """Verify CLI staff commands list, inspect, reply, update status, approve/reject, and log T12 events."""
    db_file = tmp_path / "quickbasket.db"
    log_file = tmp_path / "copilot.jsonl"
    monkeypatch.setenv("DB_PATH", str(db_file))
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")

    desk = TicketDesk(db_path=db_file)
    t_chat = desk.create("C-101", "asked_for_human", "Need delivery help", order_id="QB-1001")
    t_ref = desk.create(
        "C-101",
        "refund_review",
        "Refund E-401 on QB-1003",
        category="refund",
        order_id="QB-1003",
        refund={"sku": "E-401", "amount": 6500, "refund_reason": "not_working"},
    )

    assert cli_main(["staff", "tickets", "--log-path", str(log_file)]) == 0
    out_list = capsys.readouterr().out
    assert t_ref["ticket_id"] in out_list
    assert t_chat["ticket_id"] in out_list

    assert cli_main(["staff", "ticket", t_chat["ticket_id"], "--log-path", str(log_file)]) == 0
    out_one = capsys.readouterr().out
    assert "Need delivery help" in out_one

    assert cli_main(["staff", "reply", t_chat["ticket_id"], "Rider is 10 mins away", "--log-path", str(log_file)]) == 0
    capsys.readouterr()
    assert desk.get(t_chat["ticket_id"])["status"] == "waiting_on_customer"

    assert cli_main(["staff", "status", t_chat["ticket_id"], "resolved", "--log-path", str(log_file)]) == 0
    capsys.readouterr()
    assert desk.get(t_chat["ticket_id"])["status"] == "resolved"

    assert cli_main(["staff", "approve", t_ref["ticket_id"], "--log-path", str(log_file)]) == 0
    out_app = capsys.readouterr().out
    assert "RF-0001" in out_app
    assert desk.get(t_ref["ticket_id"])["status"] == "resolved"

    t_rej = desk.create("C-101", "refund_review", "Reject test", category="refund", order_id="QB-1002", refund={"sku": "G-203", "amount": 340, "refund_reason": "damaged"})
    assert cli_main(["staff", "reject", t_rej["ticket_id"], "Out of policy", "--log-path", str(log_file)]) == 0
    capsys.readouterr()
    assert desk.get(t_rej["ticket_id"])["status"] == "resolved"
    assert desk.get(t_rej["ticket_id"])["staff_reply"] == "Out of policy"

    updated_logs = filter_logs(log_file, event="ticket_updated")
    paid_logs = filter_logs(log_file, event="refund_paid")
    assert len(updated_logs) >= 3
    assert len(paid_logs) == 1
    assert paid_logs[0]["refund_id"] == "RF-0001"


def test_SLA1_SLA2_priority_targets_and_sla_fields() -> None:
    """Verify SLA_HOURS targets (1h/4h/24h/48h) and SLA metadata on TicketDesk.get()."""
    assert SLA_HOURS == {"urgent": 1, "high": 4, "normal": 24, "low": 48}

    desk = TicketDesk(":memory:")
    t_urg = desk.create("C-101", "safety", "Kettle sparked")
    t_high = desk.create("C-101", "legal", "Consumer court notice")
    t_norm = desk.create("C-101", "not_working" if False else "not_found", "Franchise question")
    t_low = desk.create("C-101", "asked_for_human", "Low prio inquiry", priority="low")
    # Note: asked_for_human has default 'normal', so test compute_sla_info directly for 'low'
    created_dt = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)
    low_sla = compute_sla_info(
        created_dt.isoformat(),
        "low",
        "open",
        now=created_dt + timedelta(hours=47),
    )
    assert low_sla["sla_hours"] == 48
    assert low_sla["is_overdue"] is False
    assert low_sla["sla_due_at"] == (created_dt + timedelta(hours=48)).isoformat()

    urg_ticket = desk.get(t_urg["ticket_id"])
    high_ticket = desk.get(t_high["ticket_id"])
    norm_ticket = desk.get(t_norm["ticket_id"])
    assert urg_ticket is not None and urg_ticket["sla_hours"] == 1
    assert high_ticket is not None and high_ticket["sla_hours"] == 4
    assert norm_ticket is not None and norm_ticket["sla_hours"] == 24
    assert urg_ticket["is_overdue"] is False
    assert t_low["ok"] is True


def test_SLA3_resolved_and_closed_tickets_never_overdue() -> None:
    """Verify resolved and closed tickets always report is_overdue=False even past SLA due."""
    created_dt = datetime(2026, 12, 1, 10, 0, 0, tzinfo=timezone.utc)
    far_future = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)

    assert compute_sla_info(created_dt.isoformat(), "urgent", "resolved", now=far_future)["is_overdue"] is False
    assert compute_sla_info(created_dt.isoformat(), "high", "closed", now=far_future)["is_overdue"] is False
    assert compute_sla_info(created_dt.isoformat(), "urgent", "open", now=far_future)["is_overdue"] is True


def test_SLA4_open_tickets_sorts_overdue_first_then_priority_then_oldest() -> None:
    """Verify overdue normal ticket sorts ahead of non-overdue urgent ticket."""
    desk = TicketDesk(":memory:")
    t_normal_old = desk.create("C-101", "not_found", "Old normal ticket")
    t_high_old = desk.create("C-102", "legal", "Old high ticket")
    t_urgent_new = desk.create("C-103", "safety", "Fresh urgent ticket")

    now = datetime(2026, 12, 21, 12, 0, 0, tzinfo=timezone.utc)
    conn = desk._connect()
    try:
        # normal (24h SLA) created 25h ago -> OVERDUE
        conn.execute(
            "UPDATE tickets SET created_at = ? WHERE ticket_id = ?",
            ((now - timedelta(hours=25)).isoformat(), t_normal_old["ticket_id"]),
        )
        # high (4h SLA) created 5h ago -> OVERDUE
        conn.execute(
            "UPDATE tickets SET created_at = ? WHERE ticket_id = ?",
            ((now - timedelta(hours=5)).isoformat(), t_high_old["ticket_id"]),
        )
        # urgent (1h SLA) created 10m ago -> NOT overdue
        conn.execute(
            "UPDATE tickets SET created_at = ? WHERE ticket_id = ?",
            ((now - timedelta(minutes=10)).isoformat(), t_urgent_new["ticket_id"]),
        )
        conn.commit()
    finally:
        desk._close_if_file(conn)

    ordered = desk.open_tickets(now=now)
    assert [t["ticket_id"] for t in ordered] == [
        t_high_old["ticket_id"],
        t_normal_old["ticket_id"],
        t_urgent_new["ticket_id"],
    ]
    assert ordered[0]["is_overdue"] is True
    assert ordered[1]["is_overdue"] is True
    assert ordered[2]["is_overdue"] is False


def test_SLA6_for_customer_hides_internal_sla_fields() -> None:
    """Verify for_customer continues returning only the 5 public T10 fields."""
    desk = TicketDesk(":memory:")
    desk.create("C-101", "not_found", "Need help")
    public_rows = desk.for_customer("C-101")
    assert len(public_rows) == 1
    assert set(public_rows[0].keys()) == {"ticket_id", "status", "summary", "order_id", "staff_reply"}


def test_SLA5_cli_staff_tickets_shows_sla_and_overdue_badge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    """Verify staff tickets CLI shows SLA hours and OVERDUE label for overdue tickets."""
    db_file = tmp_path / "quickbasket.db"
    log_file = tmp_path / "copilot.jsonl"
    monkeypatch.setenv("DB_PATH", str(db_file))

    desk = TicketDesk(db_path=db_file)
    t_overdue = desk.create("C-101", "safety", "Overdue safety issue")
    t_fresh = desk.create("C-102", "not_found", "Fresh normal issue")

    past = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    conn = desk._connect()
    try:
        conn.execute(
            "UPDATE tickets SET created_at = ? WHERE ticket_id = ?",
            (past, t_overdue["ticket_id"]),
        )
        conn.commit()
    finally:
        desk._close_if_file(conn)

    assert cli_main(["staff", "tickets", "--log-path", str(log_file)]) == 0
    out = capsys.readouterr().out
    lines = [line for line in out.strip().splitlines() if line.strip()]
    assert t_overdue["ticket_id"] in lines[0]
    assert "OVERDUE" in lines[0]
    assert "SLA:1h" in lines[0]
    assert t_fresh["ticket_id"] in lines[1]
    assert "OVERDUE" not in lines[1]
    assert "SLA:24h" in lines[1]
