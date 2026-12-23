"use client";

import { useSyncExternalStore } from "react";
import ChatWorkspace from "@/components/ChatWorkspace";
import LoginForm from "@/components/LoginForm";
import { LoginResponse } from "@/lib/api";

const SESSION_KEY = "qb_customer_session";
const SESSION_EVENT = "qb-session-change";

function subscribeSession(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(SESSION_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(SESSION_EVENT, callback);
  };
}

function getSessionSnapshot(): string | null {
  try {
    return sessionStorage.getItem(SESSION_KEY);
  } catch {
    return null;
  }
}

function getServerSnapshot(): string | null {
  return null;
}

function parseSession(raw: string | null): LoginResponse | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as LoginResponse;
    if (parsed && parsed.token && parsed.customer_id) {
      return parsed;
    }
  } catch {
    // Ignore malformed storage
  }
  return null;
}

export default function Home() {
  const rawSession = useSyncExternalStore(
    subscribeSession,
    getSessionSnapshot,
    getServerSnapshot,
  );
  const session = parseSession(rawSession);

  function handleLoginSuccess(nextSession: LoginResponse) {
    sessionStorage.setItem(SESSION_KEY, JSON.stringify(nextSession));
    window.dispatchEvent(new Event(SESSION_EVENT));
  }

  function handleLogout() {
    sessionStorage.removeItem(SESSION_KEY);
    window.dispatchEvent(new Event(SESSION_EVENT));
  }

  if (!session) {
    return <LoginForm onSuccess={handleLoginSuccess} />;
  }

  return <ChatWorkspace session={session} onLogout={handleLogout} />;
}
