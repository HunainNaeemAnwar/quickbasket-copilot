export interface LoginResponse {
  token: string;
  customer_id: string;
  name: string;
}

export interface TicketSummary {
  ticket_id: string;
  status: string;
}

export interface ChatResponse {
  chat_id: string;
  reply: string;
  sources: string[];
  ticket: TicketSummary | null;
}

export interface CustomerTicket {
  ticket_id: string;
  status: string;
  summary: string;
  order_id: string | null;
  staff_reply: string;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/$/, "");

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, options);
  } catch {
    throw new ApiError(
      0,
      "Unable to reach QuickBasket support right now. Please try again.",
    );
  }

  let data: Record<string, unknown> = {};
  try {
    data = (await response.json()) as Record<string, unknown>;
  } catch {
    // Non-JSON response fallback
  }

  if (!response.ok) {
    const detail =
      typeof data.detail === "string" && data.detail.trim()
        ? data.detail
        : "Something went wrong. Please try again.";
    throw new ApiError(response.status, detail);
  }

  return data as unknown as T;
}

export function login(
  customerId: string,
  last4: string,
): Promise<LoginResponse> {
  return requestJson<LoginResponse>("/api/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ customer_id: customerId.trim(), last4: last4.trim() }),
  });
}

export function logout(token: string): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>("/api/logout", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function sendChat(
  token: string,
  chatId: string,
  message: string,
): Promise<ChatResponse> {
  return requestJson<ChatResponse>("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ chat_id: chatId, message }),
  });
}

export async function streamChat(
  token: string,
  chatId: string,
  message: string,
  onToken: (chunk: string) => void,
): Promise<ChatResponse> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}/api/chat/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ chat_id: chatId, message }),
    });
  } catch {
    throw new ApiError(
      0,
      "Unable to reach QuickBasket support right now. Please try again.",
    );
  }

  if (!response.ok) {
    let data: Record<string, unknown> = {};
    try {
      data = (await response.json()) as Record<string, unknown>;
    } catch {
      // Non-JSON response fallback
    }
    const detail =
      typeof data.detail === "string" && data.detail.trim()
        ? data.detail
        : "Something went wrong. Please try again.";
    throw new ApiError(response.status, detail);
  }

  if (!response.body) {
    throw new ApiError(500, "Streaming response body was empty.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let donePayload: ChatResponse | null = null;

  const processBlock = (block: string) => {
    const trimmed = block.trim();
    if (!trimmed) return;
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of trimmed.split("\n")) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    try {
      const parsed = JSON.parse(rawJson) as Record<string, unknown>;
      if (eventName === "token" && typeof parsed.text === "string") {
        onToken(parsed.text);
      } else if (eventName === "done") {
        donePayload = parsed as unknown as ChatResponse;
      }
    } catch {
      // Ignore malformed SSE chunk
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      processBlock(block);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }

  if (!donePayload) {
    throw new ApiError(500, "Stream ended unexpectedly. Please try again.");
  }
  return donePayload;
}

export async function getMyTickets(token: string): Promise<CustomerTicket[]> {
  const data = await requestJson<{ tickets?: CustomerTicket[] }>("/api/tickets", {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
  return Array.isArray(data.tickets) ? data.tickets : [];
}

// --- Staff Portal API (Feature 14) ---

export interface StaffLoginResponse {
  token: string;
  role: string;
}

export interface StaffRefundDetails {
  sku: string;
  amount: number;
  refund_reason: string;
}

export interface StaffTicket {
  ticket_id: string;
  customer_id: string;
  order_id: string | null;
  category: string;
  priority: string;
  status: string;
  reason: string;
  summary: string;
  chat_summary: string;
  internal_note: string;
  staff_reply: string;
  refund: StaffRefundDetails | null;
  created_at: string;
  updated_at: string;
  sla_hours: number;
  sla_due_at: string;
  is_overdue: boolean;
}

export interface StaffApproveResponse {
  ok: boolean;
  refund_id: string;
  amount: number;
  ticket: StaffTicket;
}

export interface StaffRejectResponse {
  ok: boolean;
  ticket: StaffTicket;
}

export function staffLogin(password: string): Promise<StaffLoginResponse> {
  return requestJson<StaffLoginResponse>("/api/staff/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password }),
  });
}

export function staffLogout(token: string): Promise<{ ok: boolean }> {
  return requestJson<{ ok: boolean }>("/api/staff/logout", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export async function getStaffTickets(token: string): Promise<StaffTicket[]> {
  const data = await requestJson<{ tickets?: StaffTicket[] }>(
    "/api/staff/tickets",
    {
      method: "GET",
      headers: { Authorization: `Bearer ${token}` },
    },
  );
  return Array.isArray(data.tickets) ? data.tickets : [];
}

export function getStaffTicket(
  token: string,
  ticketId: string,
): Promise<StaffTicket> {
  return requestJson<StaffTicket>(`/api/staff/tickets/${ticketId}`, {
    method: "GET",
    headers: { Authorization: `Bearer ${token}` },
  });
}

export function replyStaffTicket(
  token: string,
  ticketId: string,
  text: string,
): Promise<StaffTicket> {
  return requestJson<StaffTicket>(`/api/staff/tickets/${ticketId}/reply`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ text }),
  });
}

export function updateStaffTicketStatus(
  token: string,
  ticketId: string,
  status: string,
): Promise<StaffTicket> {
  return requestJson<StaffTicket>(`/api/staff/tickets/${ticketId}/status`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ status }),
  });
}

export function approveStaffRefund(
  token: string,
  ticketId: string,
): Promise<StaffApproveResponse> {
  return requestJson<StaffApproveResponse>(
    `/api/staff/tickets/${ticketId}/approve`,
    {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
    },
  );
}

export function rejectStaffRefund(
  token: string,
  ticketId: string,
  reason: string,
): Promise<StaffRejectResponse> {
  return requestJson<StaffRejectResponse>(
    `/api/staff/tickets/${ticketId}/reject`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ reason }),
    },
  );
}
