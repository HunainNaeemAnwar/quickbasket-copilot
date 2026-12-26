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
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-slate-900 px-3 py-1 text-xs font-semibold text-white">
            QuickBasket Staff Desk
          </div>
          <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
            Staff Sign In
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Enter the support staff password to manage open tickets and refund
            approvals.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="staff-password"
              className="block text-sm font-medium text-slate-700"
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
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900/15 disabled:bg-slate-100"
            />
          </div>

          {error && (
            <div
              role="alert"
              className="rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-700"
            >
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? "Signing in…" : "Sign in to Staff Desk"}
          </button>
        </form>

        <div className="mt-6 border-t border-slate-100 pt-4 text-center text-xs text-slate-500">
          Looking for customer support?{" "}
          <Link
            href="/"
            className="font-medium text-emerald-700 hover:underline"
          >
            Go to Customer Chat
          </Link>
        </div>
      </div>
    </main>
  );
}
