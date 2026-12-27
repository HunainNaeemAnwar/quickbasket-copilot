"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { ApiError, StaffLoginResponse, staffLogin } from "@/lib/api";

interface StaffLoginFormProps {
  onSuccess: (session: StaffLoginResponse) => void;
}

export default function StaffLoginForm({ onSuccess }: StaffLoginFormProps) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!password.trim()) {
      setError("Please enter the staff password.");
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await staffLogin(password);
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
            <span className="inline-flex items-center gap-2 rounded-full bg-slate-900/5 px-3 py-1 text-xs font-semibold text-slate-800 ring-1 ring-slate-900/10">
              <span className="h-2 w-2 rounded-full bg-amber-500" />
              Staff Operations
            </span>
            <span className="font-mono text-[11px] font-medium text-slate-400">
              Protected
            </span>
          </div>

          <h1 className="mt-5 text-3xl font-bold tracking-[-0.03em] text-slate-900">
            Staff Desk
          </h1>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-500">
            Sign in to triage SLA-prioritized tickets, reply to customers, and
            review refund requests.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="staff-password"
              className="block text-xs font-semibold uppercase tracking-wider text-slate-500"
            >
              Staff Password
            </label>
            <input
              id="staff-password"
              type="password"
              autoComplete="current-password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-2xl border border-slate-200/80 bg-white/75 px-4 py-3 text-sm text-slate-900 placeholder:text-slate-400 shadow-xs transition focus:border-slate-900/40 focus:bg-white focus:outline-none focus:ring-4 focus:ring-slate-900/10 disabled:opacity-60"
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
            {isSubmitting ? "Signing in…" : "Open Staff Desk"}
          </button>
        </form>

        <div className="mt-7 flex items-center justify-between border-t border-slate-200/60 pt-5 text-xs text-slate-500">
          <span>Looking for customer chat?</span>
          <Link
            href="/"
            className="font-semibold text-slate-800 transition hover:text-emerald-800"
          >
            Customer Portal →
          </Link>
        </div>
      </div>
    </main>
  );
}
