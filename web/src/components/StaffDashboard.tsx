"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  ApiError,
  StaffLoginResponse,
  StaffTicket,
  approveStaffRefund,
  getStaffTickets,
  rejectStaffRefund,
  replyStaffTicket,
  staffLogout,
  updateStaffTicketStatus,
} from "@/lib/api";

interface StaffDashboardProps {
  session: StaffLoginResponse;
  onLogout: () => void;
}

const PRIORITY_STYLES: Record<string, string> = {
  urgent: "bg-red-100 text-red-800 border-red-200",
  high: "bg-orange-100 text-orange-800 border-orange-200",
  normal: "bg-sky-100 text-sky-800 border-sky-200",
  low: "bg-slate-100 text-slate-700 border-slate-200",
};

const STATUS_OPTIONS = [
  "open",
  "in_progress",
  "waiting_on_customer",
  "resolved",
  "closed",
];

export default function StaffDashboard({
  session,
  onLogout,
}: StaffDashboardProps) {
  const [tickets, setTickets] = useState<StaffTicket[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [replyText, setReplyText] = useState("");
  const [rejectReason, setRejectReason] = useState("");
  const [statusDrafts, setStatusDrafts] = useState<Record<string, string>>({});
  const [isBusy, setIsBusy] = useState(false);

  const loadTickets = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const list = await getStaffTickets(session.token);
      setTickets(list);
      setSelectedId((prev) => {
        if (prev && list.some((t) => t.ticket_id === prev)) return prev;
        return list.length > 0 ? list[0].ticket_id : null;
      });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        onLogout();
        return;
      }
      setError(
        err instanceof ApiError ? err.message : "Failed to load open tickets.",
      );
    } finally {
      setIsLoading(false);
    }
  }, [session.token, onLogout]);

  useEffect(() => {
    let active = true;
    getStaffTickets(session.token)
      .then((list) => {
        if (!active) return;
        setTickets(list);
        setSelectedId((prev) => {
          if (prev && list.some((t) => t.ticket_id === prev)) return prev;
          return list.length > 0 ? list[0].ticket_id : null;
        });
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 401) {
          onLogout();
          return;
        }
        setError(
          err instanceof ApiError
            ? err.message
            : "Failed to load open tickets.",
        );
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [session.token, onLogout]);

  const selectedTicket =
    tickets.find((t) => t.ticket_id === selectedId) ?? null;
  const nextStatus = selectedTicket
    ? (statusDrafts[selectedTicket.ticket_id] ?? selectedTicket.status)
    : "in_progress";

  async function handleLogout() {
    try {
      await staffLogout(session.token);
    } catch {
      // Clear local session even if server already expired it
    }
    onLogout();
  }

  async function handleReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedTicket || !replyText.trim()) return;
    setIsBusy(true);
    setError(null);
    setNotice(null);
    try {
      await replyStaffTicket(
        session.token,
        selectedTicket.ticket_id,
        replyText.trim(),
      );
      setReplyText("");
      setNotice(`Reply sent on ${selectedTicket.ticket_id}.`);
      await loadTickets();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Reply failed.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleStatusUpdate() {
    if (!selectedTicket) return;
    setIsBusy(true);
    setError(null);
    setNotice(null);
    try {
      await updateStaffTicketStatus(
        session.token,
        selectedTicket.ticket_id,
        nextStatus,
      );
      setNotice(`Updated ${selectedTicket.ticket_id} status to ${nextStatus}.`);
      await loadTickets();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Status update failed.",
      );
    } finally {
      setIsBusy(false);
    }
  }

  async function handleApproveRefund() {
    if (!selectedTicket) return;
    setIsBusy(true);
    setError(null);
    setNotice(null);
    try {
      const res = await approveStaffRefund(
        session.token,
        selectedTicket.ticket_id,
      );
      setNotice(
        `Refund ${res.refund_id} (Rs ${res.amount}) approved and ${selectedTicket.ticket_id} resolved.`,
      );
      await loadTickets();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Refund approval failed.",
      );
    } finally {
      setIsBusy(false);
    }
  }

  async function handleRejectRefund() {
    if (!selectedTicket) return;
    if (!rejectReason.trim()) {
      setError("Please enter a rejection reason before rejecting.");
      return;
    }
    setIsBusy(true);
    setError(null);
    setNotice(null);
    try {
      await rejectStaffRefund(
        session.token,
        selectedTicket.ticket_id,
        rejectReason.trim(),
      );
      setRejectReason("");
      setNotice(
        `Refund rejected on ${selectedTicket.ticket_id} and ticket resolved.`,
      );
      await loadTickets();
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : "Refund rejection failed.",
      );
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
                Staff Desk
              </span>
              <h1 className="text-lg font-bold text-slate-900">
                QuickBasket Open Tickets
              </h1>
            </div>
            <p className="text-xs text-slate-500">
              Sorted overdue-first, then priority and oldest first.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Link
              href="/"
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Customer Chat
            </Link>
            <button
              type="button"
              onClick={() => void loadTickets()}
              disabled={isLoading || isBusy}
              className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {isLoading ? "Refreshing…" : "Refresh"}
            </button>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {error && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}
        {notice && (
          <div
            role="status"
            className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          >
            {notice}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Ticket Queue */}
          <section className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                <h2 className="text-sm font-semibold text-slate-900">
                  Open Queue ({tickets.length})
                </h2>
              </div>

              {isLoading ? (
                <div className="p-6 text-center text-sm text-slate-500">
                  Loading tickets…
                </div>
              ) : tickets.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">
                  No open tickets right now.
                </div>
              ) : (
                <ul className="divide-y divide-slate-100">
                  {tickets.map((ticket) => {
                    const isSelected = ticket.ticket_id === selectedId;
                    const prioStyle =
                      PRIORITY_STYLES[ticket.priority] ??
                      PRIORITY_STYLES.normal;
                    return (
                      <li key={ticket.ticket_id}>
                        <button
                          type="button"
                          onClick={() => setSelectedId(ticket.ticket_id)}
                          className={`w-full px-4 py-3.5 text-left transition ${
                            isSelected
                              ? "bg-slate-900/5 ring-1 ring-inset ring-slate-900/15"
                              : "hover:bg-slate-50"
                          }`}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-mono text-xs font-bold text-slate-900">
                              {ticket.ticket_id}
                            </span>
                            <div className="flex flex-wrap items-center gap-1.5">
                              {ticket.is_overdue && (
                                <span className="rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-white">
                                  OVERDUE
                                </span>
                              )}
                              <span className="rounded-full border border-slate-200 bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                                SLA:{ticket.sla_hours}h
                              </span>
                              <span
                                className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase ${prioStyle}`}
                              >
                                {ticket.priority}
                              </span>
                            </div>
                          </div>
                          <p className="mt-1.5 line-clamp-2 text-sm font-medium text-slate-800">
                            {ticket.summary}
                          </p>
                          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            <span>{ticket.customer_id}</span>
                            <span>•</span>
                            <span>{ticket.status}</span>
                            {ticket.order_id && (
                              <>
                                <span>•</span>
                                <span>{ticket.order_id}</span>
                              </>
                            )}
                          </div>
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          </section>

          {/* Ticket Detail & Actions */}
          <section className="lg:col-span-7">
            {!selectedTicket ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500 shadow-sm">
                Select a ticket from the queue to view details and take action.
              </div>
            ) : (
              <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="font-mono text-lg font-bold text-slate-900">
                        {selectedTicket.ticket_id}
                      </h2>
                      {selectedTicket.is_overdue && (
                        <span className="rounded-full bg-red-600 px-2.5 py-0.5 text-xs font-bold text-white">
                          OVERDUE
                        </span>
                      )}
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {selectedTicket.status}
                      </span>
                    </div>
                    <p className="mt-1 text-sm text-slate-600">
                      Customer{" "}
                      <span className="font-semibold text-slate-900">
                        {selectedTicket.customer_id}
                      </span>
                      {selectedTicket.order_id && (
                        <>
                          {" "}
                          • Order{" "}
                          <span className="font-semibold text-slate-900">
                            {selectedTicket.order_id}
                          </span>
                        </>
                      )}{" "}
                      • Reason:{" "}
                      <span className="font-medium text-slate-800">
                        {selectedTicket.reason}
                      </span>
                    </p>
                  </div>
                  <div className="text-right text-xs text-slate-500">
                    <div>SLA: {selectedTicket.sla_hours}h</div>
                    <div>Category: {selectedTicket.category}</div>
                  </div>
                </div>

                <div className="space-y-3 text-sm">
                  <div>
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Summary
                    </h3>
                    <p className="mt-1 text-slate-800">
                      {selectedTicket.summary}
                    </p>
                  </div>

                  {selectedTicket.chat_summary && (
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Chat Summary
                      </h3>
                      <p className="mt-1 rounded-lg bg-slate-50 p-3 text-slate-700">
                        {selectedTicket.chat_summary}
                      </p>
                    </div>
                  )}

                  {selectedTicket.internal_note && (
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Internal Notes
                      </h3>
                      <p className="mt-1 whitespace-pre-wrap rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-950">
                        {selectedTicket.internal_note}
                      </p>
                    </div>
                  )}

                  {selectedTicket.staff_reply && (
                    <div>
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                        Latest Staff Reply
                      </h3>
                      <p className="mt-1 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-emerald-950">
                        {selectedTicket.staff_reply}
                      </p>
                    </div>
                  )}
                </div>

                {/* Refund Approval / Rejection */}
                {selectedTicket.refund && (
                  <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-4">
                    <h3 className="text-sm font-semibold text-indigo-950">
                      Refund Review Request
                    </h3>
                    <p className="mt-1 text-xs text-indigo-900">
                      SKU: <strong>{selectedTicket.refund.sku}</strong> •
                      Amount: <strong>Rs {selectedTicket.refund.amount}</strong>{" "}
                      • Reason:{" "}
                      <strong>{selectedTicket.refund.refund_reason}</strong>
                    </p>
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                      <button
                        type="button"
                        onClick={() => void handleApproveRefund()}
                        disabled={isBusy}
                        className="rounded-lg bg-emerald-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-800 disabled:opacity-50"
                      >
                        Approve Refund
                      </button>
                      <input
                        type="text"
                        placeholder="Rejection reason…"
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                        disabled={isBusy}
                        className="flex-1 rounded-lg border border-indigo-200 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={() => void handleRejectRefund()}
                        disabled={isBusy}
                        className="rounded-lg bg-red-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
                      >
                        Reject Refund
                      </button>
                    </div>
                  </div>
                )}

                {/* Reply Form */}
                <form
                  onSubmit={(e) => void handleReply(e)}
                  className="space-y-2 border-t border-slate-100 pt-4"
                >
                  <label
                    htmlFor="staff-reply"
                    className="block text-xs font-semibold uppercase tracking-wide text-slate-500"
                  >
                    Reply to Customer
                  </label>
                  <textarea
                    id="staff-reply"
                    rows={3}
                    placeholder="Write a helpful reply for the customer…"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    disabled={isBusy}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
                  />
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={isBusy || !replyText.trim()}
                      className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      Send Reply
                    </button>
                  </div>
                </form>

                {/* Status Transition */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <div className="flex items-center gap-2">
                    <label
                      htmlFor="ticket-status"
                      className="text-xs font-semibold uppercase tracking-wide text-slate-500"
                    >
                      Status
                    </label>
                    <select
                      id="ticket-status"
                      value={nextStatus}
                      onChange={(e) =>
                        setStatusDrafts((prev) => ({
                          ...prev,
                          [selectedTicket.ticket_id]: e.target.value,
                        }))
                      }
                      disabled={isBusy}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900 focus:border-slate-900 focus:outline-none"
                    >
                      {STATUS_OPTIONS.map((status) => (
                        <option key={status} value={status}>
                          {status}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleStatusUpdate()}
                    disabled={isBusy || nextStatus === selectedTicket.status}
                    className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50"
                  >
                    Update Status
                  </button>
                </div>
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
