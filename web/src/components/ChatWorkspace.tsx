"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import {
  ApiError,
  LoginResponse,
  TicketSummary,
  logout,
  streamChat,
} from "@/lib/api";
import TicketsPanel from "@/components/TicketsPanel";

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  sources?: string[];
  ticket?: TicketSummary | null;
}

interface ChatWorkspaceProps {
  session: LoginResponse;
  onLogout: () => void;
}

function makeChatId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `chat-${crypto.randomUUID().slice(0, 8)}`;
  }
  return `chat-${Date.now()}`;
}

export default function ChatWorkspace({
  session,
  onLogout,
}: ChatWorkspaceProps) {
  const [chatId, setChatId] = useState<string>(makeChatId);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [showTickets, setShowTickets] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  async function submitMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || isSending) return;

    setError(null);
    setShowTickets(false);

    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text: trimmed,
    };
    const botId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsSending(true);

    try {
      const res = await streamChat(session.token, chatId, trimmed, (chunk) => {
        setMessages((prev) => {
          const exists = prev.some((m) => m.id === botId);
          if (!exists) {
            return [...prev, { id: botId, role: "assistant", text: chunk }];
          }
          return prev.map((m) =>
            m.id === botId ? { ...m, text: m.text + chunk } : m,
          );
        });
      });

      setMessages((prev) => {
        const exists = prev.some((m) => m.id === botId);
        const finalMsg: ChatMessage = {
          id: botId,
          role: "assistant",
          text: res.reply,
          sources: res.sources,
          ticket: res.ticket,
        };
        if (!exists) {
          return [...prev, finalMsg];
        }
        return prev.map((m) => (m.id === botId ? finalMsg : m));
      });
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          onLogout();
          return;
        }
        setError(err.message);
      } else {
        setError("Could not send message. Please try again.");
      }
    } finally {
      setIsSending(false);
    }
  }

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage(input);
  }

  function handleNewChat() {
    if (isSending) return;
    setChatId(makeChatId());
    setMessages([]);
    setError(null);
    setShowTickets(false);
  }

  async function handleLogout() {
    try {
      await logout(session.token);
    } catch {
      // Clear local session even if backend token already expired
    }
    onLogout();
  }

  return (
    <div className="flex h-screen flex-col">
      {/* Floating Frosted Glass Header */}
      <header className="z-10 px-3 pt-3 sm:px-6 sm:pt-4">
        <div className="qb-glass mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 rounded-3xl px-4 py-2.5 sm:px-5">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-slate-900 font-mono text-xs font-bold text-white shadow-sm">
              QB
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2">
                <h1 className="truncate text-sm font-bold tracking-tight text-slate-900 sm:text-base">
                  QuickBasket Support
                </h1>
                <span className="hidden items-center gap-1.5 rounded-full bg-emerald-500/10 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 sm:inline-flex">
                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                  Online
                </span>
              </div>
              <p className="truncate text-xs text-slate-500">
                {session.name}{" "}
                <span className="font-mono text-[11px] text-slate-400">
                  ({session.customer_id})
                </span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowTickets((prev) => !prev)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                showTickets
                  ? "bg-slate-900 text-white shadow-xs"
                  : "bg-white/60 text-slate-700 ring-1 ring-slate-900/10 hover:bg-white"
              }`}
            >
              My tickets
            </button>

            <button
              type="button"
              disabled={isSending}
              onClick={() => void submitMessage("I want to talk to a person")}
              className="rounded-full bg-amber-500/12 px-3.5 py-1.5 text-xs font-semibold text-amber-900 ring-1 ring-amber-500/25 transition hover:bg-amber-500/20 disabled:opacity-50"
            >
              Talk to a person
            </button>

            <button
              type="button"
              disabled={isSending}
              onClick={handleNewChat}
              className="rounded-full bg-white/60 px-3.5 py-1.5 text-xs font-semibold text-slate-700 ring-1 ring-slate-900/10 transition hover:bg-white disabled:opacity-50"
            >
              New chat
            </button>

            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-full bg-white/40 px-3 py-1.5 text-xs font-semibold text-slate-500 ring-1 ring-slate-900/8 transition hover:bg-red-50 hover:text-red-700 hover:ring-red-200"
            >
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col overflow-hidden">
        {showTickets ? (
          <div className="flex-1 overflow-hidden px-3 py-4 sm:px-6">
            <TicketsPanel
              token={session.token}
              onUnauthorized={onLogout}
              onClose={() => setShowTickets(false)}
            />
          </div>
        ) : (
          <>
            <div className="flex-1 overflow-y-auto px-3 py-6 sm:px-6">
              {messages.length === 0 ? (
                <div className="qb-glass mx-auto mt-6 max-w-xl rounded-[2rem] p-7 sm:p-9">
                  <span className="inline-flex items-center gap-2 rounded-full bg-emerald-950/5 px-3 py-1 text-xs font-semibold text-emerald-900 ring-1 ring-emerald-900/10">
                    Karachi Express Support
                  </span>
                  <h2 className="mt-4 text-2xl font-bold tracking-[-0.02em] text-slate-900">
                    Assalam-o-Alaikum, {session.name}
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-slate-500">
                    Ask about your orders, delivery times, product prices, or
                    refunds in English, Urdu, or Roman Urdu.
                  </p>

                  <div className="mt-6 border-t border-slate-200/60 pt-5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                      Suggested questions
                    </p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {[
                        "How much is the delivery fee?",
                        "Show my orders",
                        "What is your refund policy?",
                        "Mera order kab tak ayega?",
                      ].map((prompt) => (
                        <button
                          key={prompt}
                          type="button"
                          onClick={() => void submitMessage(prompt)}
                          className="rounded-full border border-white/80 bg-white/75 px-3.5 py-2 text-xs font-medium text-slate-700 shadow-xs transition hover:bg-white hover:text-slate-950 hover:shadow-sm active:scale-[0.98]"
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="space-y-4 pb-4">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`flex ${
                        msg.role === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      <div
                        className={`max-w-[88%] px-4.5 py-3.5 text-sm sm:max-w-[78%] ${
                          msg.role === "user"
                            ? "rounded-[1.5rem] rounded-br-md bg-slate-900 text-white shadow-md shadow-slate-900/10"
                            : "qb-glass rounded-[1.5rem] rounded-bl-md text-slate-800"
                        }`}
                      >
                        <p className="whitespace-pre-wrap leading-relaxed">
                          {msg.text}
                        </p>

                        {msg.role === "assistant" &&
                          msg.sources &&
                          msg.sources.length > 0 && (
                            <div className="mt-3 border-t border-slate-200/60 pt-2.5">
                              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                                Sources
                              </p>
                              <div className="mt-1.5 flex flex-wrap gap-1.5">
                                {msg.sources.map((src) => (
                                  <span
                                    key={src}
                                    className="rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-900/8"
                                  >
                                    {src}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}

                        {msg.role === "assistant" && msg.ticket && (
                          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-200/80 bg-amber-50/80 px-3 py-2 text-xs text-amber-950 backdrop-blur-sm">
                            <div className="flex items-center gap-2">
                              <span className="font-semibold">Ticket</span>
                              <span className="rounded-full bg-white/90 px-2 py-0.5 font-mono font-bold text-amber-950 ring-1 ring-amber-300/60">
                                {msg.ticket.ticket_id}
                              </span>
                            </div>
                            <span className="rounded-full bg-amber-200/70 px-2.5 py-0.5 text-[11px] font-semibold capitalize">
                              {msg.ticket.status.replaceAll("_", " ")}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}

                  {isSending && (
                    <div className="flex justify-start">
                      <div className="qb-glass-soft inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-medium text-slate-500 shadow-xs">
                        <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-600" />
                        typing…
                      </div>
                    </div>
                  )}
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            {error && (
              <div className="mx-3 mb-2 rounded-2xl border border-red-200/80 bg-red-50/85 px-4 py-2.5 text-xs font-medium text-red-700 backdrop-blur-md sm:mx-6">
                {error}
              </div>
            )}

            {/* Floating Pill Composer */}
            <form
              onSubmit={handleFormSubmit}
              className="px-3 pb-4 pt-2 sm:px-6 sm:pb-6"
            >
              <div className="qb-glass flex items-center gap-2 rounded-full p-1.5 pl-4 transition focus-within:ring-4 focus-within:ring-slate-900/8">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask anything in English, Urdu, or Roman Urdu…"
                  disabled={isSending}
                  className="min-w-0 flex-1 bg-transparent py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none disabled:opacity-60"
                />
                <button
                  type="submit"
                  disabled={isSending || !input.trim()}
                  className="shrink-0 rounded-full bg-slate-900 px-5 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Send
                </button>
              </div>
            </form>
          </>
        )}
      </main>
    </div>
  );
}
