"use client";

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
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-8">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="mb-6">
          <div className="inline-flex items-center gap-2 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
            QuickBasket Support
          </div>
          <h1 className="mt-3 text-2xl font-bold tracking-tight text-slate-900">
            Customer Sign In
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Sign in with your customer ID and the last 4 digits of your phone
            number.
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="customer-id"
              className="block text-sm font-medium text-slate-700"
            >
              Customer ID
            </label>
            <input
              id="customer-id"
              type="text"
              autoComplete="username"
              placeholder="e.g. C-101"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 disabled:bg-slate-100"
            />
          </div>

          <div>
            <label
              htmlFor="last4"
              className="block text-sm font-medium text-slate-700"
            >
              Last 4 Phone Digits
            </label>
            <input
              id="last4"
              type="password"
              inputMode="numeric"
              maxLength={4}
              autoComplete="current-password"
              placeholder="••••"
              value={last4}
              onChange={(e) => setLast4(e.target.value.replace(/\D/g, ""))}
              disabled={isSubmitting}
              className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 disabled:bg-slate-100"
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
            className="w-full rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 focus:outline-none focus:ring-2 focus:ring-emerald-600 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting ? "Signing in…" : "Start Chat"}
          </button>
        </form>
      </div>
    </main>
  );
}
