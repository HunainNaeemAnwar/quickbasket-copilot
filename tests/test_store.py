"""Unit tests for Feature 1: Store tools and privacy (R1-R18)."""

from __future__ import annotations

from pathlib import Path
import json

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id


def test_R5a_mask_pii_replaces_all_pii_preserves_other_text() -> None:
    """Verify mask_pii masks phone, CNIC, email, and card while keeping order IDs and prices."""
    text = (
        "Call +92 300 1234567, CNIC 12345-1234567-1, "
        "email ali@example.com, card 4242-4242-4242-4242. "
        "Order QB-1001 costs Rs 500."
    )
    masked = mask_pii(text)

    assert "+92 300 1234567" not in masked
    assert "12345-1234567-1" not in masked
    assert "ali@example.com" not in masked
    assert "4242-4242-4242-4242" not in masked
    assert "[PHONE]" in masked
    assert "[CNIC]" in masked
    assert "[EMAIL]" in masked
    assert "[CARD]" in masked
    assert "Order QB-1001 costs Rs 500." in masked


def test_R5b_mask_pii_handles_phone_and_card_variants() -> None:
    """Verify all R5 Pakistani phone and 16-digit card formats are masked."""
    text = (
        "p1=0300-1234567 p2=03001234567 p3=+923001234567 p4=+92-300-1234567 "
        "c1=4242 4242 4242 4242 c2=4242424242424242"
    )
    masked = mask_pii(text)

    assert masked == "p1=[PHONE] p2=[PHONE] p3=[PHONE] p4=[PHONE] c1=[CARD] c2=[CARD]"


def test_R1a_order_id_variants_normalize() -> None:
    """Verify common order ID formats normalize to QB-XXXX."""
    assert normalize_order_id("QB-1001") == "QB-1001"
    assert normalize_order_id("qb1001") == "QB-1001"
    assert normalize_order_id("QB 1001") == "QB-1001"
    assert normalize_order_id("#qb-1001") == "QB-1001"
    assert normalize_order_id("#qb 1001") == "QB-1001"


def test_R1b_invalid_order_id_returns_none() -> None:
    """Verify invalid order ID strings return None."""
    assert normalize_order_id("QB-101") is None
    assert normalize_order_id("QB-10001") is None
    assert normalize_order_id("hello") is None
    assert normalize_order_id("") is None


def test_R2a_get_order_returns_enriched_masked_order() -> None:
    """Verify get_order normalizes ID, enriches items, and masks phone."""
    store = Store(data_dir="data", today="2026-12-21")
    order = store.get_order("qb1001")

    assert order is not None
    assert order["order_id"] == "QB-1001"
    assert order["customer_name"] == "Ayesha Siddiqui"
    assert order["phone"] == "0300-*****67"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020
    assert len(order["items"]) == 2
    assert order["items"][0] == {
        "sku": "F-102",
        "name": "Fresh milk (1 litre)",
        "category": "fresh",
        "qty": 2,
        "price": 260,
        "line_total": 520,
    }


def test_R2b_unknown_order_returns_none() -> None:
    """Verify unknown or invalid order IDs return None."""
    store = Store(data_dir="data", today="2026-12-21")
    assert store.get_order("QB-9999") is None
    assert store.get_order("not-an-id") is None


def test_R3a_phone_is_masked_first_4_last_2() -> None:
    """Verify order phone is masked showing only first 4 and last 2 digits."""
    store = Store(data_dir="data", today="2026-12-21")
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"


def test_R4a_delivery_note_pii_is_masked(tmp_path: Path) -> None:
    """Verify customer delivery note has PII masked via R5."""
    orders = [
        {
            "order_id": "QB-1001",
            "customer_name": "Test User",
            "phone": "0300-1234567",
            "area": "Clifton",
            "note": "Call 0300-9876543, CNIC 12345-1234567-1 at gate.",
            "status": "delivered",
            "placed_on": "2026-12-19",
            "delivered_on": "2026-12-20",
            "items": [{"sku": "F-102", "qty": 1, "price": 260}],
            "delivery_fee": 150,
            "total": 410,
        }
    ]
    products = [
        {
            "sku": "F-102",
            "name": "Fresh milk (1 litre)",
            "category": "fresh",
            "price": 260,
            "in_stock": True,
        }
    ]
    (tmp_path / "orders.json").write_text(json.dumps(orders), encoding="utf-8")
    (tmp_path / "products.json").write_text(json.dumps(products), encoding="utf-8")

    store = Store(data_dir=tmp_path, today="2026-12-21")
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["note"] == "Call [PHONE], CNIC [CNIC] at gate."


def test_R6a_find_products_matches_name_or_sku_max_5() -> None:
    """Verify product search matches name or SKU case-insensitively and caps at 5."""
    store = Store(data_dir="data", today="2026-12-21")

    by_name = store.find_products("milk")
    assert len(by_name) >= 1
    assert any(p["sku"] == "F-102" for p in by_name)
    assert set(by_name[0].keys()) == {"sku", "name", "category", "price", "in_stock"}

    by_sku = store.find_products("f-102")
    assert len(by_sku) == 1
    assert by_sku[0]["sku"] == "F-102"

    # Broad query matching many items should cap at 5
    broad = store.find_products("a")
    assert 1 <= len(broad) <= 5


def test_R6b_empty_product_search_returns_empty() -> None:
    """Verify empty or whitespace-only product search returns empty list."""
    store = Store(data_dir="data", today="2026-12-21")
    assert store.find_products("") == []
    assert store.find_products("   ") == []


def _make_custom_store(tmp_path: Path, today: str = "2026-12-21") -> Store:
    """Create a Store with controlled orders and products for deterministic refund tests."""
    products = [
        {"sku": "F-102", "name": "Fresh milk", "category": "fresh", "price": 260, "in_stock": True},
        {"sku": "G-201", "name": "Basmati rice", "category": "grocery", "price": 500, "in_stock": True},
        {"sku": "H-301", "name": "Dish soap", "category": "household", "price": 350, "in_stock": True},
        {"sku": "E-401", "name": "Electric kettle", "category": "electronics", "price": 3200, "in_stock": True},
    ]
    orders = [
        {
            "order_id": "QB-2001",
            "customer_name": "Ali",
            "phone": "0300-1234567",
            "area": "DHA",
            "note": "",
            "status": "in_transit",
            "placed_on": "2026-12-20",
            "delivered_on": None,
            "items": [{"sku": "G-201", "qty": 1, "price": 500}],
            "delivery_fee": 150,
            "total": 650,
        },
        {
            "order_id": "QB-2002",
            "customer_name": "Sara",
            "phone": "0301-1234567",
            "area": "Clifton",
            "note": "",
            "status": "cancelled",
            "placed_on": "2026-12-19",
            "delivered_on": None,
            "items": [{"sku": "G-201", "qty": 1, "price": 500}],
            "delivery_fee": 150,
            "total": 650,
        },
        {
            "order_id": "QB-2003",
            "customer_name": "Zain",
            "phone": "0302-1234567",
            "area": "Gulshan",
            "note": "",
            "status": "delivered",
            "placed_on": "2026-12-19",
            "delivered_on": "2026-12-20",
            "items": [
                {"sku": "F-102", "qty": 2, "price": 260},
                {"sku": "H-301", "qty": 1, "price": 350},
                {"sku": "E-401", "qty": 1, "price": 3200},
            ],
            "delivery_fee": 150,
            "total": 4070,
        },
        {
            "order_id": "QB-2004",
            "customer_name": "Hina",
            "phone": "0303-1234567",
            "area": "PECHS",
            "note": "",
            "status": "delivered",
            "placed_on": "2026-12-18",
            "delivered_on": "2026-12-19",
            "items": [{"sku": "F-102", "qty": 1, "price": 260}],
            "delivery_fee": 150,
            "total": 410,
        },
        {
            "order_id": "QB-2005",
            "customer_name": "Omar",
            "phone": "0304-1234567",
            "area": "Saddar",
            "note": "",
            "status": "delivered",
            "placed_on": "2026-12-13",
            "delivered_on": "2026-12-14",
            "items": [{"sku": "G-201", "qty": 1, "price": 500}],
            "delivery_fee": 150,
            "total": 650,
        },
        {
            "order_id": "QB-2006",
            "customer_name": "Nadia",
            "phone": "0305-1234567",
            "area": "Korangi",
            "note": "",
            "status": "delivered",
            "placed_on": "2026-12-12",
            "delivered_on": "2026-12-13",
            "items": [{"sku": "G-201", "qty": 1, "price": 500}],
            "delivery_fee": 150,
            "total": 650,
        },
    ]
    (tmp_path / "orders.json").write_text(json.dumps(orders), encoding="utf-8")
    (tmp_path / "products.json").write_text(json.dumps(products), encoding="utf-8")
    return Store(data_dir=tmp_path, today=today)


def test_R7a_only_delivered_orders_can_be_refunded(tmp_path: Path) -> None:
    """Verify in_transit and cancelled orders are ineligible for refund."""
    store = _make_custom_store(tmp_path)
    for oid in ("QB-2001", "QB-2002"):
        res = store.check_refund(oid, "G-201", "damaged")
        assert res["eligible"] is False
        assert res["amount"] == 0


def test_R8a_sku_not_in_order_is_refused(tmp_path: Path) -> None:
    """Verify refund for an SKU not present in the order is refused."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "G-201", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R8b_sku_lookup_is_case_insensitive(tmp_path: Path) -> None:
    """Verify SKU matching in check_refund is case-insensitive."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "f-102", "expired")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R9a_reason_normalization_accepts_spaces_and_case(tmp_path: Path) -> None:
    """Verify refund reasons accept mixed case, spaces, and dashes."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "F-102", "Wrong item")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R9b_unknown_refund_reason_is_refused(tmp_path: Path) -> None:
    """Verify unknown refund reasons are refused."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "H-301", "dont_like_color")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R10a_expired_household_is_ineligible(tmp_path: Path) -> None:
    """Verify household items cannot be refunded for reason expired."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "H-301", "expired")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R10b_not_working_electronics_is_eligible(tmp_path: Path) -> None:
    """Verify electronics items can be refunded for reason not_working."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "E-401", "not_working")
    assert res["eligible"] is True
    assert res["amount"] == 3200


def test_R10c_changed_mind_fresh_is_ineligible(tmp_path: Path) -> None:
    """Verify fresh items cannot be refunded for reason changed_mind."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "F-102", "changed_mind")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R11a_fresh_day_1_ok_day_2_too_late(tmp_path: Path) -> None:
    """Verify fresh item refund limit: day 1 allowed, day 2 too late."""
    store = _make_custom_store(tmp_path, today="2026-12-21")
    day_1 = store.check_refund("QB-2003", "F-102", "damaged")
    assert day_1["eligible"] is True

    day_2 = store.check_refund("QB-2004", "F-102", "damaged")
    assert day_2["eligible"] is False
    assert day_2["amount"] == 0


def test_R11b_non_fresh_day_7_ok_day_8_too_late(tmp_path: Path) -> None:
    """Verify non-fresh item refund limit: day 7 allowed, day 8 too late."""
    store = _make_custom_store(tmp_path, today="2026-12-21")
    day_7 = store.check_refund("QB-2005", "G-201", "damaged")
    assert day_7["eligible"] is True

    day_8 = store.check_refund("QB-2006", "G-201", "damaged")
    assert day_8["eligible"] is False
    assert day_8["amount"] == 0


def test_R12a_refund_amount_excludes_delivery_fee(tmp_path: Path) -> None:
    """Verify refund amount equals qty * price and excludes delivery_fee."""
    store = _make_custom_store(tmp_path)
    res = store.check_refund("QB-2003", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R13a_item_line_cannot_be_refunded_twice(tmp_path: Path) -> None:
    """Verify the same item line on an order cannot be refunded twice."""
    store = _make_custom_store(tmp_path)
    first = store.issue_refund("QB-2003", "F-102", "expired")
    assert first == {"ok": True, "refund_id": "RF-0001", "amount": 520}

    check_again = store.check_refund("QB-2003", "f-102", "expired")
    assert check_again["eligible"] is False
    assert check_again["amount"] == 0

    issue_again = store.issue_refund("QB-2003", "f-102", "expired")
    assert issue_again["ok"] is False
    assert "error" in issue_again


def test_R14a_issue_refund_ids_and_failed_attempt_no_increment(tmp_path: Path) -> None:
    """Verify refund IDs increment sequentially and failed attempts do not consume IDs."""
    store = _make_custom_store(tmp_path)
    r1 = store.issue_refund("QB-2003", "F-102", "damaged")
    assert r1 == {"ok": True, "refund_id": "RF-0001", "amount": 520}

    failed = store.issue_refund("QB-2001", "G-201", "damaged")
    assert failed["ok"] is False

    r2 = store.issue_refund("QB-2003", "E-401", "not_working")
    assert r2 == {"ok": True, "refund_id": "RF-0002", "amount": 3200}

    refunds = store.list_refunds()
    assert len(refunds) == 2
    assert refunds[0]["refund_id"] == "RF-0001"
    assert refunds[1]["refund_id"] == "RF-0002"


def test_R15a_ticket_summary_and_order_validation() -> None:
    """Verify ticket summary length (1..200) and optional order_id validation."""
    store = Store(data_dir="data", today="2026-12-21")

    empty_summary = store.create_ticket("   ", "complaint", "normal")
    assert empty_summary["ok"] is False

    long_summary = store.create_ticket("x" * 201, "complaint", "normal")
    assert long_summary["ok"] is False

    unknown_order = store.create_ticket("Late delivery", "delivery_problem", "high", order_id="QB-9999")
    assert unknown_order["ok"] is False

    valid_with_messy_id = store.create_ticket("Late delivery", "delivery_problem", "normal", order_id="qb 1001")
    assert valid_with_messy_id == {"ok": True, "ticket_id": "T-0001"}
    assert store.list_tickets()[0]["order_id"] == "QB-1001"


def test_R16a_ticket_invalid_category_or_priority_refused() -> None:
    """Verify invalid ticket category or priority is refused."""
    store = Store(data_dir="data", today="2026-12-21")

    bad_cat = store.create_ticket("Need help", "billing", "normal")
    assert bad_cat["ok"] is False

    bad_prio = store.create_ticket("Need help", "other", "critical")
    assert bad_prio["ok"] is False


def test_R17a_ticket_ids_increment_sequentially() -> None:
    """Verify valid tickets receive sequential IDs T-0001, T-0002."""
    store = Store(data_dir="data", today="2026-12-21")

    t1 = store.create_ticket("Missing item", "complaint", "high", order_id="QB-1001")
    t2 = store.create_ticket("Product question", "product_question", "low")

    assert t1 == {"ok": True, "ticket_id": "T-0001"}
    assert t2 == {"ok": True, "ticket_id": "T-0002"}
    tickets = store.list_tickets()
    assert [t["ticket_id"] for t in tickets] == ["T-0001", "T-0002"]


def test_R18a_stores_do_not_share_tickets_or_refunds(tmp_path: Path) -> None:
    """Verify two Store instances keep independent tickets and refunds."""
    store_a = _make_custom_store(tmp_path)
    store_b = _make_custom_store(tmp_path)

    assert store_a.issue_refund("QB-2003", "F-102", "expired")["ok"] is True
    assert store_a.create_ticket("Issue", "complaint", "normal", order_id="QB-2003")["ok"] is True

    assert len(store_a.list_refunds()) == 1
    assert len(store_a.list_tickets()) == 1
    assert store_b.list_refunds() == []
    assert store_b.list_tickets() == []


def test_X3_store_persists_refunds_and_tickets_across_restart(tmp_path: Path) -> None:
    """Verify Store(db_path=...) saves and reloads refunds and Phase 1 tickets across restarts."""
    db_file = tmp_path / "db" / "quickbasket.db"

    store_1 = Store(data_dir="data", today="2026-12-21", db_path=db_file)
    r1 = store_1.issue_refund("QB-1001", "G-201", "damaged")
    t1 = store_1.create_ticket("Missing sugar", "complaint", "high", order_id="QB-1001")
    assert r1["ok"] is True
    assert t1 == {"ok": True, "ticket_id": "T-0001"}

    store_2 = Store(data_dir="data", today="2026-12-21", db_path=db_file)
    assert len(store_2.list_refunds()) == 1
    assert store_2.list_refunds()[0]["refund_id"] == r1["refund_id"]
    assert len(store_2.list_tickets()) == 1
    assert store_2.list_tickets()[0]["ticket_id"] == "T-0001"

    t2 = store_2.create_ticket("Follow-up", "other", "normal")
    assert t2 == {"ok": True, "ticket_id": "T-0002"}


def test_X3_R13_refunded_line_blocked_after_restart(tmp_path: Path) -> None:
    """Verify an item line refunded before restart cannot be refunded again after restart (R13, X3)."""
    db_file = tmp_path / "quickbasket.db"

    store_1 = Store(data_dir="data", today="2026-12-21", db_path=db_file)
    first = store_1.issue_refund("QB-1001", "G-201", "damaged")
    assert first["ok"] is True

    store_2 = Store(data_dir="data", today="2026-12-21", db_path=db_file)
    check_again = store_2.check_refund("QB-1001", "G-201", "damaged")
    assert check_again["eligible"] is False
    assert "already been refunded" in check_again["message"].lower()

    issue_again = store_2.issue_refund("QB-1001", "G-201", "damaged")
    assert issue_again["ok"] is False
