# Spec: Customer Web Chat

- Feature: 11 Customer web chat (Phase 2, Feature 7)
- Status: Draft

> A spec says WHAT and WHY. No code, file names or libraries.

## 1. Goal
Provide a clean, responsive customer-facing web chat interface so QuickBasket customers can log in, chat with the customer support assistant, view cited help-center sources, track created support tickets and staff replies, request a human agent, and manage their session—without exposing any API keys or secrets in the browser.

## 2. User stories
- As a customer, I want to log in using my customer ID and the last 4 digits of my phone number, and see a clear error message if login fails or is temporarily locked.
- As a customer, I want to send messages in a chat interface, see a typing indicator while the assistant responds, and avoid accidental duplicate submissions.
- As a customer, I want to see the help-center sources under each answer so I can trust where policy information came from.
- As a customer, I want to see the ticket number and status whenever my issue is handed over to the support team.
- As a customer, I want a "My tickets" view to check the status of my open/resolved tickets and read any staff replies.
- As a customer, I want a one-click "Talk to a person" button when I want human help immediately.
- As a customer, I want "New chat" and "Log out" buttons to start a fresh conversation or end my session cleanly, on both desktop and phone screens.

## 3. Rules

### Authentication & Session
- **W1 (Login Screen):** The app opens with a login screen asking for `customer_id` and the last 4 digits of the customer's phone number. Failed logins (401) and lockouts (429) display a clear, user-friendly error message without revealing whether a customer ID exists.
- **W7 (New Chat & Log Out):**
  - A **"New chat"** action clears the current chat view and starts a fresh conversation with a new chat identifier.
  - A **"Log out"** action calls the logout endpoint, clears the stored session token and local state, and returns the user to the login screen.

### Chat Experience
- **W2 (Chat UI & Loading State):** The chat screen displays the message history, a message input box, and a Send button. While a message is being processed, the Send button is disabled and a `"typing…"` indicator is shown. Rate-limit (429) or server/network errors show a polite, non-crashing message.
- **W3 (Source Citations):** Under each assistant reply, any returned help-center `sources` are displayed clearly.
- **W4 (Ticket Banner / Badge):** When a reply creates or references a `ticket`, the UI clearly displays the ticket's number (`ticket_id`) and `status`.

### Tickets & Human Handover
- **W5 (My Tickets View):** A **"My tickets"** view fetches and lists the logged-in customer's own tickets, showing each ticket's number, status, summary, optional order ID, and any staff reply (never internal notes or other customers' tickets).
- **W6 (Talk to a Person):** A **"Talk to a person"** button sends a handover message to the chat (triggering the `asked_for_human` handover flow) so the customer gets a ticket number and status without needing to type a special phrase.

### Security & Responsiveness
- **W8 & G18 (No Secrets & Mobile-Friendly):** The web frontend contains zero API keys, secrets, or internal prompts, communicates only with the configured backend API endpoints, and renders cleanly on phone-sized screens as well as desktop.

## 4. Acceptance Criteria
1. **W1:** Unauthenticated users see the login form; invalid credentials show the backend's error message clearly; valid login transitions to the chat screen with the customer's name/ID.
2. **W2:** Sending a message disables the Send button, shows `"typing…"`, appends the user message and assistant reply, and re-enables input once complete.
3. **W3–W4:** Assistant messages render `sources` when present and show `ticket_id` + `status` when a ticket is returned.
4. **W5:** Opening "My tickets" displays the customer's tickets with status and `staff_reply` (or an empty state if none exist).
5. **W6:** Clicking "Talk to a person" initiates a human handover through the chat API and displays the resulting ticket details.
6. **W7:** "New chat" resets the conversation thread; "Log out" invalidates the session on the backend and returns to the login screen.
7. **W8 & G18:** No API keys or secrets exist anywhere in the frontend files; layout is usable on mobile viewport widths (e.g., 375px) without horizontal overflow.
8. **Phase 1 & 2 Verification:** Backend continues serving CORS/API cleanly, and `uv run pytest` passes with zero regressions.
