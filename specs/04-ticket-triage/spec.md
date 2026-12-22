# Spec: Ticket triage (Bonus)

- Feature: 04 Ticket triage
- Status: Done

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Every day hundreds of customer messages arrive on WhatsApp and in the app. Before a full support conversation begins, staff need a fast, single-shot classification command that turns any customer message into a consistent, structured triage record—with deterministic safety, legal, order-ID, and summary rules enforced in plain logic so critical issues are never missed.

## 2. User stories
- As a support staff member, I want to run a command on a single customer message and get its category, priority, language, order ID, one-line summary, and whether a human must handle it, so I can route and sort incoming messages quickly.
- As a support lead, I want safety emergencies and legal/public-complaint threats to be escalated deterministically regardless of what the AI predicts, so that dangerous or high-risk cases always reach a human immediately.
- As a support lead, I want triage accuracy evaluated on our benchmark cases before going live, so we know it classifies at least 9 out of 12 cases into the right category.

## 3. Rules

- **R19:** A separate command reads one customer message and produces a structured answer with the exact same shape every time:
  - `category`: one of `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other` (`R16`)
  - `priority`: one of `low`, `normal`, `high`, `urgent` (`R16`)
  - `language`: one of `english`, `urdu`, `roman_urdu`, `mixed`
  - `order_id`: normalized order ID (like `QB-1001`) or none (default none)
  - `summary`: a one-line summary
  - `needs_human`: true or false
- **R20:** The order ID is always in the form `QB-1001`, or none. If the AI misses it (or returns an unnormalized form) while the customer message contains one (in any `R1` format such as `qb1001`, `QB 1001`, `#qb-1001`), use the normalized order ID from the message.
- **R21:** Safety words make the priority `urgent` and set `needs_human` to true:
  `fire`, `smoke`, `spark`, `sparks`, `shock`, `burn`, `burnt`, `poison`, `poisoning`, `vomit`, `vomiting`, `sick`, `hospital`, `aag`, `dhuan`, `dhuaan`, `bimar`, `bimaar`, `ulti` (matched as whole words, any capitalization).
- **R22:** Legal or public complaint words make the priority at least `high` (preserving `urgent` if already `urgent`) and set `needs_human` to true:
  `lawyer`, `wakeel`, `court`, `police`, `legal`, `viral`, `social media`, `facebook`, `tiktok` (any capitalization).
- **R23:** The summary is a single line of at most 120 characters.
- **G11 (triage eval):** When running the benchmark cases in `evals/cases.jsonl`, also run ticket triage on each message; a case passes when the predicted `category` is in `categories`. Target: at least 9 out of 12.

## 4. Acceptance Criteria
1. Structured triage output always contains the exact 6 fields (`category`, `priority`, `language`, `order_id`, `summary`, `needs_human`) with valid allowed values.
2. `R20`: Any `R1`-format order ID in the message is extracted and normalized to `QB-XXXX` when the AI omits it; invalid/non-existent-format IDs become none.
3. `R21`: Any whole-word safety keyword (case-insensitive) in the message forces `priority = "urgent"` and `needs_human = True`, even if the AI returned a lower priority or `needs_human = False`.
4. `R22`: Any legal/public-complaint keyword (case-insensitive) in the message raises `priority` to at least `"high"` (without downgrading `"urgent"`) and forces `needs_human = True`.
5. `R23`: `summary` is always single-line and at most 120 characters.
6. `triage_message` calls structured output on the passed-in model once and then applies the deterministic priority rules, without creating any model internally.
7. The CLI `triage` command accepts a message string and prints the triage result.
8. At least 6 offline unit tests in `tests/test_triage.py` pass via `uv run pytest` with zero real API calls.
9. `evals/run_evals.py` evaluates triage category accuracy on `evals/cases.jsonl` and records the score (>= 9/12) in `evals/results.md`.
