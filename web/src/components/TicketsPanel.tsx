"use client";

import { useEffect, useState } from "react";
import { ApiError, CustomerTicket, getMyTickets } from "@/lib/api";

interface TicketsPanelProps {
  token: string;
  onUnauthorized: () => void;
  onClose?: () => void;
}

const STATUS_STYLES: Record<string, string> = {
  open: "bg-amber-500/12 text-amber-900 ring-amber-500/25",
  in_progress: "bg-sky-500/12 text-sky-900 ring-sky-500/25",
  waiting_on_customer: "bg-purple-500/12 text-purple-900 ring-purple-500/25",
  resolved: "bg-emerald-500/12 text-emerald-900 ring-emerald-500/25",
  closed: "bg-slate-500/10 text-slate-700 ring-slate-500/20",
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
    <section className="qb-glass flex h-full flex-col overflow-hidden rounded-[2rem]">
      <div className="flex items-center justify-between border-b border-slate-200/60 px-5 py-4 sm:px-6">
        <div>
          <h2 className="text-base font-bold tracking-tight text-slate-900">
            My Tickets
          </h2>
          <p className="text-xs text-slate-500">
            Updates and replies from QuickBasket support.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleRefresh}
            disabled={isLoading}
            className="rounded-full bg-white/75 px-3.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-slate-900/10 transition hover:bg-white disabled:opacity-50"
          >
            {isLoading ? "Loading…" : "Refresh"}
          </button>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-full bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800"
            >
              Back to Chat
            </button>
          )}
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-5 sm:p-6">
        {error && (
          <div className="mb-4 rounded-2xl border border-red-200/80 bg-red-50/80 px-4 py-3 text-xs font-medium text-red-700">
            {error}
          </div>
        )}

        {!isLoading && !error && tickets.length === 0 && (
          <div className="qb-glass-soft rounded-3xl p-8 text-center">
            <p className="text-sm font-semibold text-slate-800">
              No support tickets yet
            </p>
            <p className="mt-1 text-xs text-slate-500">
              When our team creates a ticket for your order or request, it will
              appear here.
            </p>
          </div>
        )}

        <ul className="space-y-3">
          {tickets.map((t) => {
            const badgeStyle =
              STATUS_STYLES[t.status] ??
              "bg-slate-500/10 text-slate-700 ring-slate-500/20";
            return (
              <li
                key={t.ticket_id}
                className="qb-glass-soft rounded-3xl p-4 transition hover:bg-white/75"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-white px-2.5 py-0.5 font-mono text-xs font-bold text-slate-900 ring-1 ring-slate-900/8">
                      {t.ticket_id}
                    </span>
                    {t.order_id && (
                      <span className="font-mono text-xs text-slate-500">
                        Order {t.order_id}
                      </span>
                    )}
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ring-1 ${badgeStyle}`}
                  >
                    {t.status.replaceAll("_", " ")}
                  </span>
                </div>
                <p className="mt-2.5 text-sm leading-relaxed text-slate-800">
                  {t.summary}
                </p>
                {t.staff_reply && (
                  <div className="mt-3 rounded-2xl border border-emerald-200/70 bg-emerald-50/75 px-3.5 py-2.5 text-xs leading-relaxed text-emerald-950">
                    <span className="font-bold">Staff reply: </span>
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
