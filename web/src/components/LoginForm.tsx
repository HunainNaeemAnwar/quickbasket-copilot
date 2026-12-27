"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { ApiError, LoginResponse, login } from "@/lib/api";

interface LoginFormProps {
  onSuccess: (session: LoginResponse) => void;
}

export default function LoginForm({ onSuccess }: LoginFormProps) {
  const [customerId, setCustomerId] = useState("");
  const [last4, setLast4] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!customerId.trim() || !last4.trim()) {
      setError("Please enter your customer ID and last 4 phone digits.");
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await login(customerId, last4);
      onSuccess(session);
    } catch (err) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Could not sign in. Please try again.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-4 py-12">
      <div className="qb-glass w-full max-w-md rounded-[2rem] p-7 sm:p-9">
        <div className="mb-7">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-2 rounded-full bg-emerald-950/5 px-3 py-1 text-xs font-semibold text-emerald-900 ring-1 ring-emerald-900/10">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              QuickBasket Karachi
            </span>
            <span className="font-mono text-[11px] font-medium text-slate-400">
              Support
            </span>
          </div>

          <h1 className="mt-5 text-3xl font-bold tracking-[-0.03em] text-slate-900">
            Welcome back
          </h1>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
            Sign in with your customer ID and last 4 phone digits to track
            orders, check refunds, or chat with support.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <div className="flex items-center justify-between">
              <label
                htmlFor="customer-id"
                className="block text-xs font-semibold uppercase tracking-wider text-slate-500"
              >
                Customer ID
              </label>
              <span className="font-mono text-[11px] text-slate-400">
                e.g. C-101
              </span>
            </div>
            <input
              id="customer-id"
              type="text"
              autoComplete="username"
              placeholder="C-101"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-2xl border border-slate-200/80 bg-white/75 px-4 py-3 font-mono text-sm text-slate-900 placeholder:text-slate-400 shadow-xs transition focus:border-emerald-700/50 focus:bg-white focus:outline-none focus:ring-4 focus:ring-emerald-600/10 disabled:opacity-60"
            />
          </div>

          <div>
            <label
              htmlFor="last4"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-500"
            >
              Last 4 Digits of Phone
            </label>
            <input
              id="last4"
              type="password"
              inputMode="numeric"
              maxLength={4}
              placeholder="••••"
              value={last4}
              onChange={(e) => setLast4(e.target.value)}
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-2xl border border-slate-200/80 bg-white/75 px-4 py-3 font-mono text-sm tracking-[0.25em] text-slate-900 placeholder:text-slate-400 shadow-xs transition focus:border-emerald-700/50 focus:bg-white focus:outline-none focus:ring-4 focus:ring-emerald-600/10 disabled:opacity-60"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-2xl border border-red-200/80 bg-red-50/80 px-4 py-3 text-xs font-medium text-red-700 backdrop-blur-sm"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="mt-2 w-full rounded-full bg-slate-900 px-5 py-3.5 text-sm font-semibold text-white shadow-md shadow-slate-900/10 transition hover:bg-slate-800 active:scale-[0.99] focus:outline-none focus:ring-4 focus:ring-slate-900/15 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? "Signing in…" : "Continue to Support"}
          </button>
        </form>

        <div className="mt-7 flex items-center justify-between border-t border-slate-200/60 pt-5 text-xs text-slate-500">
          <span>QuickBasket team?</span>
          <Link
            href="/staff"
            className="font-semibold text-slate-800 transition hover:text-emerald-800"
          >
            Staff Desk →
          </Link>
        </div>
      </div>
    </main>
  );
}
