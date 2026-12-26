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
    <div className="flex h-screen flex-col bg-slate-50">
      <header className="border-b border-slate-200 bg-white px-3 py-3 sm:px-6">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-2">
          <div className="min-w-0">
            <h1 className="truncate text-base font-bold text-slate-900 sm:text-lg">
              QuickBasket Support
            </h1>
            <p className="truncate text-xs text-slate-500">
              {session.name} ({session.customer_id})
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => setShowTickets((prev) => !prev)}
              className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition sm:px-3 ${
                showTickets
                  ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              My tickets
            </button>

            <button
              type="button"
              disabled={isSending}
              onClick={() => void submitMessage("I want to talk to a person")}
              className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-medium text-amber-800 transition hover:bg-amber-100 disabled:opacity-50 sm:px-3"
            >
              Talk to a person
            </button>

            <button
              type="button"
              disabled={isSending}
              onClick={handleNewChat}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 sm:px-3"
            >
              New chat
            </button>

            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-red-50 hover:text-red-700 sm:px-3"
            >
              Log out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col overflow-hidden">
        {showTickets ? (
          <TicketsPanel
            token={session.token}
            onUnauthorized={onLogout}
            onClose={() => setShowTickets(false)}
          />
        ) : (
          <>
            <div className="flex-1 overflow-y-auto px-3 py-4 sm:px-6">
              {messages.length === 0 ? (
                <div className="mx-auto mt-8 max-w-lg rounded-2xl border border-slate-200 bg-white p-5 text-center shadow-sm">
                  <p className="text-sm font-medium text-slate-800">
                    Assalam-o-Alaikum {session.name}! How can we help you today?
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Ask about delivery, refunds, products, or your orders in
                    English, Urdu, or Roman Urdu.
                  </p>
                  <div className="mt-4 flex flex-wrap justify-center gap-2">
                    {[
                      "How much is the delivery fee?",
                      "Show my orders",
                      "What is your refund policy?",
                    ].map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => void submitMessage(prompt)}
                        className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 hover:border-emerald-300 hover:bg-emerald-50 hover:text-emerald-800"
                      >
                        {prompt}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  {messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`flex ${
                        msg.role === "user" ? "justify-end" : "justify-start"
                      }`}
                    >
                      <div
                        className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm sm:max-w-[75%] ${
                          msg.role === "user"
                            ? "bg-emerald-600 text-white"
                            : "border border-slate-200 bg-white text-slate-800 shadow-xs"
                        }`}
                      >
                        <p className="whitespace-pre-wrap leading-relaxed">
                          {msg.text}
                        </p>

                        {msg.role === "assistant" &&
                          msg.sources &&
                          msg.sources.length > 0 && (
                            <div className="mt-2.5 border-t border-slate-100 pt-2">
                              <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-400">
                                Sources
                              </p>
                              <div className="mt-1 flex flex-wrap gap-1.5">
                                {msg.sources.map((src) => (
                                  <span
                                    key={src}
                                    className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600"
                                  >
                                    {src}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}

                        {msg.role === "assistant" && msg.ticket && (
                          <div className="mt-2.5 flex flex-wrap items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs text-amber-900">
                            <span className="font-semibold">Ticket:</span>
                            <span className="font-mono font-semibold">
                              {msg.ticket.ticket_id}
                            </span>
                            <span className="rounded-full bg-amber-200/80 px-2 py-0.5 text-[11px] font-medium">
                              {msg.ticket.status.replaceAll("_", " ")}
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}

                  {isSending && (
                    <div className="flex justify-start">
                      <div className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-500 shadow-xs">
                        typing…
                      </div>
                    </div>
                  )}
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            {error && (
              <div className="mx-3 mb-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700 sm:mx-6">
                {error}
              </div>
            )}

            <form
              onSubmit={handleFormSubmit}
              className="border-t border-slate-200 bg-white px-3 py-3 sm:px-6"
            >
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Type your message…"
                  disabled={isSending}
                  className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-600 focus:outline-none focus:ring-2 focus:ring-emerald-600/20 disabled:bg-slate-100"
                />
                <button
                  type="submit"
                  disabled={isSending || !input.trim()}
                  className="shrink-0 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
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
