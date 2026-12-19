# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (R4, R5): Write tests for `mask_pii` | Files: `tests/test_store.py` | Done when: the PII tests run and fail (module not implemented yet)
- [x] 2 (R4, R5): Implement `mask_pii` in `copilot/safety.py` | Files: `copilot/safety.py` | Done when: Task 1 PII tests pass
- [x] 3 (R1–R3, R6): Write tests for `normalize_order_id`, `get_order`, and `find_products` | Files: `tests/test_store.py` | Done when: order and product tests run and fail
- [x] 4 (R1–R3, R6): Implement `normalize_order_id`, `Store.__init__`, `get_order`, and `find_products` | Files: `copilot/store.py` | Done when: Task 3 tests pass
- [x] 5 (R7–R14): Write tests for `check_refund`, `issue_refund`, and `list_refunds` | Files: `tests/test_store.py` | Done when: refund tests run and fail
- [x] 6 (R7–R14): Implement `check_refund`, `issue_refund`, and `list_refunds` | Files: `copilot/store.py` | Done when: Task 5 tests pass
- [x] 7 (R15–R18): Write tests for `create_ticket`, `list_tickets`, and store isolation | Files: `tests/test_store.py` | Done when: ticket and isolation tests run and fail
- [x] 8 (R15–R18): Implement `create_ticket` and `list_tickets` | Files: `copilot/store.py` | Done when: Task 7 tests pass
- [x] Last: run `uv run pytest`, set `specs/01-store-tools/spec.md` status to `Done` | Done when: all tests are green
