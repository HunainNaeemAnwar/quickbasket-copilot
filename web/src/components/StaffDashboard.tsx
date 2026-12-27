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
  urgent: "bg-red-500/12 text-red-800 ring-red-500/25",
  high: "bg-amber-500/12 text-amber-900 ring-amber-500/25",
  normal: "bg-sky-500/12 text-sky-800 ring-sky-500/25",
  low: "bg-slate-500/10 text-slate-700 ring-slate-500/20",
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

  const overdueCount = tickets.filter((t) => t.is_overdue).length;
  const urgentCount = tickets.filter((t) => t.priority === "urgent").length;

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
    <div className="min-h-screen text-slate-900">
      {/* Floating Frosted Glass Header */}
      <header className="px-4 pt-4 sm:px-6">
        <div className="qb-glass mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 rounded-3xl px-5 py-3">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="rounded-full bg-slate-900 px-2.5 py-0.5 font-mono text-[11px] font-bold text-white">
                STAFF DESK
              </span>
              <h1 className="text-base font-bold tracking-tight text-slate-900 sm:text-lg">
                QuickBasket Open Tickets
              </h1>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              Sorted overdue-first, then priority and oldest first.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/"
              className="rounded-full bg-white/70 px-3.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-slate-900/10 transition hover:bg-white"
            >
              Customer Chat
            </Link>
            <button
              type="button"
              onClick={() => void loadTickets()}
              disabled={isLoading || isBusy}
              className="rounded-full bg-white/70 px-3.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-slate-900/10 transition hover:bg-white disabled:opacity-50"
            >
              {isLoading ? "Refreshing…" : "Refresh"}
            </button>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-full bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white shadow-xs transition hover:bg-slate-800"
            >
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6">
        {/* Frosted KPI Strip */}
        <div className="mb-5 grid grid-cols-3 gap-3">
          <div className="qb-glass rounded-3xl px-5 py-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Open Queue
            </p>
            <p className="mt-1 font-mono text-2xl font-bold text-slate-900">
              {tickets.length}
            </p>
          </div>
          <div className="qb-glass rounded-3xl px-5 py-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Overdue SLA
            </p>
            <p
              className={`mt-1 font-mono text-2xl font-bold ${
                overdueCount > 0 ? "text-red-600" : "text-emerald-700"
              }`}
            >
              {overdueCount}
            </p>
          </div>
          <div className="qb-glass rounded-3xl px-5 py-3.5">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Urgent
            </p>
            <p
              className={`mt-1 font-mono text-2xl font-bold ${
                urgentCount > 0 ? "text-amber-700" : "text-slate-900"
              }`}
            >
              {urgentCount}
            </p>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-2xl border border-red-200/80 bg-red-50/85 px-4 py-3 text-xs font-medium text-red-700 backdrop-blur-md"
          >
            {error}
          </div>
        )}
        {notice && (
          <div
            role="status"
            className="mb-4 rounded-2xl border border-emerald-200/80 bg-emerald-50/85 px-4 py-3 text-xs font-medium text-emerald-900 backdrop-blur-md"
          >
            {notice}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Ticket Queue */}
          <section className="lg:col-span-5">
            <div className="qb-glass overflow-hidden rounded-[2rem]">
              <div className="flex items-center justify-between border-b border-slate-200/60 px-5 py-3.5">
                <h2 className="text-sm font-bold text-slate-900">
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
                <ul className="divide-y divide-slate-200/50">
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
                          className={`w-full px-5 py-4 text-left transition ${
                            isSelected
                              ? "bg-white/85 ring-1 ring-inset ring-slate-900/10"
                              : "hover:bg-white/45"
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
                              <span className="rounded-full bg-white/80 px-2 py-0.5 font-mono text-[10px] font-semibold text-slate-600 ring-1 ring-slate-900/8">
                                SLA:{ticket.sla_hours}h
                              </span>
                              <span
                                className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ring-1 ${prioStyle}`}
                              >
                                {ticket.priority}
                              </span>
                            </div>
                          </div>
                          <p className="mt-1.5 line-clamp-2 text-sm font-medium text-slate-800">
                            {ticket.summary}
                          </p>
                          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-500">
                            <span className="font-mono">
                              {ticket.customer_id}
                            </span>
                            <span>•</span>
                            <span className="capitalize">
                              {ticket.status.replaceAll("_", " ")}
                            </span>
                            {ticket.order_id && (
                              <>
                                <span>•</span>
                                <span className="font-mono">
                                  {ticket.order_id}
                                </span>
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
              <div className="qb-glass rounded-[2rem] p-8 text-center text-sm text-slate-500">
                Select a ticket from the queue to view details and take action.
              </div>
            ) : (
              <div className="qb-glass space-y-5 rounded-[2rem] p-6 sm:p-7">
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200/60 pb-4">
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
                      <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-700 ring-1 ring-slate-900/10">
                        {selectedTicket.status.replaceAll("_", " ")}
                      </span>
                    </div>
                    <p className="mt-1.5 text-sm text-slate-500">
                      Customer{" "}
                      <span className="font-mono font-semibold text-slate-900">
                        {selectedTicket.customer_id}
                      </span>
                      {selectedTicket.order_id && (
                        <>
                          {" "}
                          • Order{" "}
                          <span className="font-mono font-semibold text-slate-900">
                            {selectedTicket.order_id}
                          </span>
                        </>
                      )}{" "}
                      • Reason:{" "}
                      <span className="font-semibold text-slate-800">
                        {selectedTicket.reason}
                      </span>
                    </p>
                  </div>
                  <div className="text-right font-mono text-xs text-slate-500">
                    <div>SLA: {selectedTicket.sla_hours}h</div>
                    <div>Category: {selectedTicket.category}</div>
                  </div>
                </div>

                <div className="space-y-3 text-sm">
                  <div>
                    <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                      Summary
                    </h3>
                    <p className="mt-1 leading-relaxed text-slate-800">
                      {selectedTicket.summary}
                    </p>
                  </div>

                  {selectedTicket.chat_summary && (
                    <div>
                      <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                        Chat Summary
                      </h3>
                      <p className="mt-1 rounded-2xl bg-white/60 p-3.5 text-slate-700 ring-1 ring-slate-900/6">
                        {selectedTicket.chat_summary}
                      </p>
                    </div>
                  )}

                  {selectedTicket.internal_note && (
                    <div>
                      <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                        Internal Notes
                      </h3>
                      <p className="mt-1 whitespace-pre-wrap rounded-2xl border border-amber-200/80 bg-amber-50/75 p-3.5 text-amber-950">
                        {selectedTicket.internal_note}
                      </p>
                    </div>
                  )}

                  {selectedTicket.staff_reply && (
                    <div>
                      <h3 className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                        Latest Staff Reply
                      </h3>
                      <p className="mt-1 rounded-2xl border border-emerald-200/80 bg-emerald-50/75 p-3.5 text-emerald-950">
                        {selectedTicket.staff_reply}
                      </p>
                    </div>
                  )}
                </div>

                {/* Refund Approval / Rejection */}
                {selectedTicket.refund && (
                  <div className="rounded-3xl border border-amber-200/80 bg-amber-50/65 p-4 backdrop-blur-sm">
                    <h3 className="text-sm font-bold text-amber-950">
                      Refund Review Request
                    </h3>
                    <p className="mt-1 text-xs text-amber-900">
                      SKU:{" "}
                      <strong className="font-mono">
                        {selectedTicket.refund.sku}
                      </strong>{" "}
                      • Amount:{" "}
                      <strong className="font-mono">
                        Rs {selectedTicket.refund.amount}
                      </strong>{" "}
                      • Reason:{" "}
                      <strong>{selectedTicket.refund.refund_reason}</strong>
                    </p>
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                      <button
                        type="button"
                        onClick={() => void handleApproveRefund()}
                        disabled={isBusy}
                        className="rounded-full bg-emerald-700 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-emerald-800 disabled:opacity-50"
                      >
                        Approve Refund
                      </button>
                      <input
                        type="text"
                        placeholder="Rejection reason…"
                        value={rejectReason}
                        onChange={(e) => setRejectReason(e.target.value)}
                        disabled={isBusy}
                        className="flex-1 rounded-full border border-amber-200 bg-white/85 px-3.5 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-900/30 focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={() => void handleRejectRefund()}
                        disabled={isBusy}
                        className="rounded-full bg-red-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-red-700 disabled:opacity-50"
                      >
                        Reject Refund
                      </button>
                    </div>
                  </div>
                )}

                {/* Reply Form */}
                <form
                  onSubmit={(e) => void handleReply(e)}
                  className="space-y-2 border-t border-slate-200/60 pt-4"
                >
                  <label
                    htmlFor="staff-reply"
                    className="block text-[11px] font-bold uppercase tracking-wider text-slate-400"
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
                    className="w-full rounded-2xl border border-slate-200/80 bg-white/75 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900/30 focus:bg-white focus:outline-none"
                  />
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={isBusy || !replyText.trim()}
                      className="rounded-full bg-slate-900 px-5 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-slate-800 disabled:opacity-50"
                    >
                      Send Reply
                    </button>
                  </div>
                </form>

                {/* Status Transition */}
                <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200/60 pt-4">
                  <div className="flex items-center gap-2">
                    <label
                      htmlFor="ticket-status"
                      className="text-[11px] font-bold uppercase tracking-wider text-slate-400"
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
                      className="rounded-full border border-slate-200/80 bg-white/85 px-3.5 py-1.5 text-xs font-semibold text-slate-900 focus:border-slate-900/30 focus:outline-none"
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
                    className="rounded-full bg-white/80 px-4 py-1.5 text-xs font-semibold text-slate-800 ring-1 ring-slate-900/10 transition hover:bg-white disabled:opacity-50"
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
