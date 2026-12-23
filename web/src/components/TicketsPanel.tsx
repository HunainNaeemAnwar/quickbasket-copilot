"use client";

import { useEffect, useState } from "react";
import { ApiError, CustomerTicket, getMyTickets } from "@/lib/api";

interface TicketsPanelProps {
  token: string;
  onUnauthorized: () => void;
  onClose?: () => void;
}

const STATUS_STYLES: Record<string, string> = {
  open: "bg-amber-100 text-amber-800",
  in_progress: "bg-blue-100 text-blue-800",
  waiting_on_customer: "bg-purple-100 text-purple-800",
  resolved: "bg-emerald-100 text-emerald-800",
  closed: "bg-slate-200 text-slate-700",
};

export default function TicketsPanel({
  token,
  onUnauthorized,
  onClose,
}: TicketsPanelProps) {
  const [tickets, setTickets] = useState<CustomerTicket[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;

    getMyTickets(token)
      .then((list) => {
        if (!active) return;
        setTickets(list);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!active) return;
        if (err instanceof ApiError) {
          if (err.status === 401) {
            onUnauthorized();
            return;
          }
          setError(err.message);
        } else {
          setError("Could not load your tickets.");
        }
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token, onUnauthorized, refreshKey]);

  function handleRefresh() {
    setIsLoading(true);
    setError(null);
    setRefreshKey((k) => k + 1);
  }

  return (
    <section className="flex h-full flex-col bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <h2 className="text-base font-semibold text-slate-900">My Tickets</h2>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleRefresh}
            disabled={isLoading}
            className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {isLoading ? "Loading…" : "Refresh"}
          </button>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-md bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-200"
            >
              Back to Chat
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-4">
        {error && (
          <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}

        {!isLoading && !error && tickets.length === 0 && (
          <p className="rounded-lg border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500">
            You do not have any support tickets yet.
          </p>
        )}

        <ul className="space-y-3">
          {tickets.map((t) => {
            const badgeStyle =
              STATUS_STYLES[t.status] ?? "bg-slate-100 text-slate-700";
            return (
              <li
                key={t.ticket_id}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-slate-900">
                    {t.ticket_id}
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${badgeStyle}`}
                  >
                    {t.status.replaceAll("_", " ")}
                  </span>
                </div>
                <p className="mt-2 text-sm text-slate-800">{t.summary}</p>
                {t.order_id && (
                  <p className="mt-1 text-xs text-slate-500">
                    Order: <span className="font-mono">{t.order_id}</span>
                  </p>
                )}
                {t.staff_reply && (
                  <div className="mt-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
                    <span className="font-semibold">Staff reply: </span>
                    {t.staff_reply}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
