# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

## 1. Approach
Build all privacy masking in `copilot/safety.py` and all store, refund, and ticket rules in `copilot/store.py` using plain Python (standard library `json`, `re`, `datetime`, `pathlib`) with no AI or global state. Write pytest unit tests first in `tests/test_store.py` covering every acceptance criterion (`R1-a` through `R18-a`), then implement `safety.py` and `store.py` to match the `TECH-REQUIREMENTS.md` Section 4 contract.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | new | `mask_pii(text)` for `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` masking (`R5`) |
| `copilot/store.py` | new | `normalize_order_id(text)` and `Store` class (`get_order`, `find_products`, `check_refund`, `issue_refund`, `create_ticket`, `list_tickets`, `list_refunds`) |
| `tests/test_store.py` | new | Unit tests for all Feature 1 rules `R1` to `R18` |

## 3. Data
`Store` loads read-only JSON from `data/orders.json` and `data/products.json` into instance attributes, and keeps per-instance lists in memory:
```python
self._refunds = [
    {"refund_id": "RF-0001", "order_id": "QB-1001", "sku": "F-102", "reason": "expired", "amount": 520}
]
self._tickets = [
    {"ticket_id": "T-0001", "summary": "Late delivery", "category": "delivery_problem", "priority": "normal", "order_id": "QB-1001"}
]
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `mask_pii(text)` | `str` | `str` with `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` | R4, R5 |
| `normalize_order_id(text)` | `str` | `"QB-1001"` or `None` | R1 |
| `Store(data_dir="data", today=None)` | `data_dir`, `today` | `Store` instance (`today=None` uses `store_today()`) | R18 |
| `store.get_order(order_id)` | `str` | order dict (masked phone & note, enriched items) or `None` | R1–R4 |
| `store.find_products(query)` | `str` | `list[dict]` (max 5) | R6 |
| `store.check_refund(order_id, sku, reason)` | `str, str, str` | `{"eligible": bool, "amount": int, "message": str}` | R7–R13 |
| `store.issue_refund(order_id, sku, reason)` | `str, str, str` | `{"ok": True, "refund_id": str, "amount": int}` or `{"ok": False, "error": str}` | R14 |
| `store.create_ticket(summary, category, priority, order_id=None)` | `str, str, str, str \| None` | `{"ok": True, "ticket_id": str}` or `{"ok": False, "error": str}` | R15–R17 |
| `store.list_tickets()` | none | `list[dict]` | R17, R18 |
| `store.list_refunds()` | none | `list[dict]` | R14, R18 |

## 5. Screens
None in Feature 1 (plain Python modules tested via pytest).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R1a_order_id_variants_normalize` | R1-a | `tests/test_store.py` |
| `test_R1b_invalid_order_id_returns_none` | R1-b | `tests/test_store.py` |
| `test_R2a_get_order_returns_enriched_masked_order` | R2-a | `tests/test_store.py` |
| `test_R2b_unknown_order_returns_none` | R2-b | `tests/test_store.py` |
| `test_R3a_phone_is_masked_first_4_last_2` | R3-a | `tests/test_store.py` |
| `test_R4a_delivery_note_pii_is_masked` | R4-a | `tests/test_store.py` |
| `test_R5a_mask_pii_replaces_all_pii_preserves_other_text` | R5-a | `tests/test_store.py` |
| `test_R6a_find_products_matches_name_or_sku_max_5` | R6-a | `tests/test_store.py` |
| `test_R6b_empty_product_search_returns_empty` | R6-b | `tests/test_store.py` |
| `test_R7a_only_delivered_orders_can_be_refunded` | R7-a | `tests/test_store.py` |
| `test_R8a_sku_not_in_order_is_refused` | R8-a | `tests/test_store.py` |
| `test_R8b_sku_lookup_is_case_insensitive` | R8-b | `tests/test_store.py` |
| `test_R9a_reason_normalization_accepts_spaces_and_case` | R9-a | `tests/test_store.py` |
| `test_R9b_unknown_refund_reason_is_refused` | R9-b | `tests/test_store.py` |
| `test_R10a_expired_household_is_ineligible` | R10-a | `tests/test_store.py` |
| `test_R10b_not_working_electronics_is_eligible` | R10-b | `tests/test_store.py` |
| `test_R10c_changed_mind_fresh_is_ineligible` | R10-c | `tests/test_store.py` |
| `test_R11a_fresh_day_1_ok_day_2_too_late` | R11-a | `tests/test_store.py` |
| `test_R11b_non_fresh_day_7_ok_day_8_too_late` | R11-b | `tests/test_store.py` |
| `test_R12a_refund_amount_excludes_delivery_fee` | R12-a | `tests/test_store.py` |
| `test_R13a_item_line_cannot_be_refunded_twice` | R13-a | `tests/test_store.py` |
| `test_R14a_issue_refund_ids_and_failed_attempt_no_increment` | R14-a | `tests/test_store.py` |
| `test_R15a_ticket_summary_and_order_validation` | R15-a | `tests/test_store.py` |
| `test_R16a_ticket_invalid_category_or_priority_refused` | R16-a | `tests/test_store.py` |
| `test_R17a_ticket_ids_increment_sequentially` | R17-a | `tests/test_store.py` |
| `test_R18a_stores_do_not_share_tickets_or_refunds` | R18-a | `tests/test_store.py` |

## 7. Risks
- Regex order in `mask_pii`: a 16-digit card number or `+92` phone number could partially overlap if regexes run in the wrong order. Run email/card/CNIC/phone patterns carefully with word/digit boundaries so order IDs (`QB-1001`) and prices are never touched.
- Date calculation in `R11`: parse `YYYY-MM-DD` with `datetime.date.fromisoformat()` so month/year boundaries are exact.
