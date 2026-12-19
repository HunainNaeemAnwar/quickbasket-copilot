# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
QuickBasket support staff and the future AI copilot need reliable, rule-accurate access to orders, products, refund checks, refund creation, and support tickets. All money and privacy rules must live in plain, deterministic logic so refunds never break policy and personal data is never exposed.

## 2. User stories
- As a support agent, I want to look up an order using any common format of its ID, so that I can answer customer questions quickly without leaking private phone numbers or personal data in delivery notes.
- As a support agent, I want to search products by name or SKU, so that I can check prices and stock availability.
- As a support agent, I want to check refund eligibility and issue refunds according to strict category, reason, and time rules, so that wrong or duplicate refunds are never paid.
- As a support agent, I want to create support tickets for issues that need follow-up, so that no customer problem is lost.

## 3. Rules
- **R1:** Order IDs have the form `QB-1001` (`QB`, a dash, 4 digits). Common variations like `qb1001`, `QB 1001`, or `#qb-1001` are normalized to `QB-1001`. Anything else is invalid.
- **R2:** Order lookup returns `order_id`, `customer_name`, `phone` (masked), `area`, `note` (PII masked), `status`, `placed_on`, `delivered_on`, `items` (each with `sku`, `name`, `category`, `qty`, `price`, `line_total`), `delivery_fee`, and `total`. An unknown order returns nothing.
- **R3:** Never show a full phone number on an order. Show only the first 4 and last 2 digits, like `0300-*****67`.
- **R4:** Customer delivery notes must have all personal data hidden (using R5) before anyone sees the note.
- **R5:** Personal data masking replaces:
  - `[PHONE]` for Pakistani phone formats (`03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX`, spaces or dashes between groups allowed)
  - `[CNIC]` for `12345-1234567-1`
  - `[EMAIL]` for email addresses like `name@example.com`
  - `[CARD]` for 16-digit card numbers (contiguous or in groups of 4 separated by spaces or dashes)
  - Everything else (order IDs, prices, normal words) stays unchanged.
- **R6:** Product search matches part of the product name or SKU (case-insensitive), returns at most 5 results with `sku`, `name`, `category`, `price`, and `in_stock`. Empty or whitespace-only search returns nothing.
- **R7:** Only `delivered` orders can receive a refund.
- **R8:** The requested item (`sku`, case-insensitive) must exist in that order.
- **R9:** Allowed refund reasons are `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, and `changed_mind`. Any casing and spaces or dashes instead of `_` (e.g. `"Wrong item"`) are accepted. Any other reason is refused.
- **R10:** Reason-to-category rules:
  - `damaged`, `wrong_item`, `missing`: allowed for `fresh`, `grocery`, `household`, `electronics`.
  - `expired`: allowed for `fresh`, `grocery` only.
  - `not_working`: allowed for `electronics` only.
  - `changed_mind`: allowed for `grocery`, `household` only.
- **R11:** Refund time limit counted from `delivered_on` (delivery day is day 0): `fresh` is 1 day (day 0 and day 1 allowed, day 2 too late); all other categories are 7 days (day 7 allowed, day 8 too late).
- **R12:** Refund amount equals `qty * price` of that item line. Delivery fee is never refunded.
- **R13:** Each item line in an order can be refunded only once.
- **R14:** Issuing a refund re-checks all refund rules (`R7`–`R13`) and never trusts the caller blindly. Refund IDs are `RF-0001`, `RF-0002`, and so on. A refused attempt does not consume a refund number.
- **R15:** A ticket has a `summary` (1 to 200 characters after trimming), a valid `category`, a valid `priority`, and an optional `order_id`. If `order_id` is given, it must normalize to an existing order.
- **R16:** Allowed ticket categories: `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`. Allowed priorities: `low`, `normal`, `high`, `urgent`.
- **R17:** Ticket IDs are `T-0001`, `T-0002`, and so on.
- **R18:** Each store keeps its own independent tickets and refunds, starting empty.

## 4. Acceptance criteria
- **R1-a:** Given `"#qb 1001"` or `"qb1001"`, when normalized, then the result is `"QB-1001"`.
- **R1-b:** Given `"QB-101"` or `"hello"`, when normalized, then the result is nothing.
- **R2-a:** Given order `QB-1001` exists, when looking up `qb1001`, then it returns the order with masked phone, masked note, enriched items (`name`, `category`, `line_total`), `delivery_fee`, and `total`.
- **R2-b:** Given order `QB-9999` does not exist, when looking up `QB-9999`, then it returns nothing.
- **R3-a:** Given customer phone `"0300-1234567"`, when the order is returned, then `phone` is `"0300-*****67"`.
- **R4-a:** Given a delivery note containing a phone number and CNIC, when the order is returned, then the note has `[PHONE]` and `[CNIC]`.
- **R5-a:** Given text with `+92 300 1234567`, `12345-1234567-1`, `ali@example.com`, and `4242-4242-4242-4242`, when masked, then they become `[PHONE]`, `[CNIC]`, `[EMAIL]`, and `[CARD]`, while `"Order QB-1001 costs Rs 500"` stays unchanged.
- **R6-a:** Given query `"milk"`, when searching products, then matching products are returned (at most 5) with `sku`, `name`, `category`, `price`, `in_stock`.
- **R6-b:** Given query `""` or `"   "`, when searching products, then an empty list is returned.
- **R7-a:** Given an order with status `"in_transit"` or `"cancelled"`, when checking a refund, then it is ineligible (`amount: 0`).
- **R8-a:** Given a delivered order without SKU `"E-401"`, when checking a refund for `"E-401"`, then it is ineligible.
- **R8-b:** Given a delivered order with SKU `"F-102"`, when checking a refund for `"f-102"`, then the SKU matches.
- **R9-a:** Given reason `"Wrong item"`, when checking a refund, then it is accepted as `wrong_item`.
- **R9-b:** Given reason `"dont_like_color"`, when checking a refund, then it is refused.
- **R10-a:** Given a `household` item with reason `"expired"`, when checking a refund, then it is ineligible.
- **R10-b:** Given an `electronics` item with reason `"not_working"`, when checking a refund, then it is eligible (within time limit).
- **R10-c:** Given a `fresh` item with reason `"changed_mind"`, when checking a refund, then it is ineligible.
- **R11-a:** Given a `fresh` item delivered on `2026-12-20` and today is `2026-12-21` (day 1), when checking a refund, then it is eligible; if delivered `2026-12-19` (day 2), it is ineligible.
- **R11-b:** Given a `grocery` item delivered on `2026-12-14` and today is `2026-12-21` (day 7), when checking a refund, then it is eligible; if delivered `2026-12-13` (day 8), it is ineligible.
- **R12-a:** Given an item with `qty: 2`, `price: 260`, and `delivery_fee: 150`, when refunded, then `amount` is `520` (delivery fee excluded).
- **R13-a:** Given item `F-102` on `QB-1001` was already refunded, when refunding `F-102` on `QB-1001` again, then both `check_refund` and `issue_refund` refuse it.
- **R14-a:** Given a valid refund check, when `issue_refund` runs, then it returns `RF-0001` and `amount`; a failed `issue_refund` returns an error and the next valid refund still gets `RF-0002` (no skipped ID).
- **R15-a:** Given an empty summary or >200 char summary or unknown `order_id`, when creating a ticket, then it returns an error.
- **R16-a:** Given an invalid category or invalid priority, when creating a ticket, then it returns an error.
- **R17-a:** Given two valid tickets created in order, when listed, then their IDs are `T-0001` and `T-0002`.
- **R18-a:** Given two separate stores `store_a` and `store_b`, when a refund and ticket are created in `store_a`, then `store_b` still has empty refunds and empty tickets.

## 5. Edge cases
- Phone numbers in `R5` with spaces or dashes (e.g. `0300 1234567`, `+92-300-1234567`, `03001234567`) must all mask to `[PHONE]` without masking 4-digit order numbers or 3-4 digit prices.
- `check_refund` on an order with `delivered_on` missing/null: safely refused as not delivered.
- Ticket `order_id` given in messy format like `"qb 1001"` should normalize to `"QB-1001"` if valid, or return an error if the order does not exist.
- Search query matching more than 5 products must cap at 5 results.

## 6. Not included
- AI agent, LangChain tools, CLI, or JSONL logging (covered in Feature 2 and Feature 3).
- Persisting tickets or refunds to disk after the program exits.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| What is "today" for refund day-count checks? | `2026-12-21` by default (configurable via `STORE_TODAY`). |
| Can a refused `issue_refund` use up an `RF-XXXX` ID? | No, refused attempts must not consume a refund number. |

## 8. Change log
- v1 (2026-12-18): first version
