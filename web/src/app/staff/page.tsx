"use client";

import { useSyncExternalStore } from "react";
import StaffDashboard from "@/components/StaffDashboard";
import StaffLoginForm from "@/components/StaffLoginForm";
import { StaffLoginResponse } from "@/lib/api";

const STAFF_SESSION_KEY = "qb_staff_session";
const STAFF_SESSION_EVENT = "qb-staff-session-change";

function subscribeStaffSession(callback: () => void): () => void {
  window.addEventListener("storage", callback);
  window.addEventListener(STAFF_SESSION_EVENT, callback);
  return () => {
    window.removeEventListener("storage", callback);
    window.removeEventListener(STAFF_SESSION_EVENT, callback);
  };
}

function getStaffSessionSnapshot(): string | null {
  try {
    return sessionStorage.getItem(STAFF_SESSION_KEY);
  } catch {
    return null;
  }
}

function getServerSnapshot(): string | null {
  return null;
}

function parseStaffSession(raw: string | null): StaffLoginResponse | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as StaffLoginResponse;
    if (parsed && parsed.token && parsed.role === "staff") {
      return parsed;
    }
  } catch {
    // Ignore malformed storage
  }
  return null;
}

export default function StaffPage() {
  const rawSession = useSyncExternalStore(
    subscribeStaffSession,
    getStaffSessionSnapshot,
    getServerSnapshot,
  );
  const session = parseStaffSession(rawSession);

  function handleLoginSuccess(nextSession: StaffLoginResponse) {
    sessionStorage.setItem(STAFF_SESSION_KEY, JSON.stringify(nextSession));
    window.dispatchEvent(new Event(STAFF_SESSION_EVENT));
  }

  function handleLogout() {
    sessionStorage.removeItem(STAFF_SESSION_KEY);
    window.dispatchEvent(new Event(STAFF_SESSION_EVENT));
  }

  if (!session) {
    return <StaffLoginForm onSuccess={handleLoginSuccess} />;
  }

  return <StaffDashboard session={session} onLogout={handleLogout} />;
}
