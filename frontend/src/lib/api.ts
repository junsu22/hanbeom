import type {
  AuthUser,
  ChatHistoryItem,
  ChatResponse,
  ConversationTurn,
  IngestResult,
  TokenResponse,
} from "@/types/chat";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || "";

// ─── Token Management ────────────────────────────────────────

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("wb_token");
}

export function setToken(token: string): void {
  localStorage.setItem("wb_token", token);
}

export function clearToken(): void {
  localStorage.removeItem("wb_token");
}

function getHeaders(): Record<string, string> {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  const token = getToken();
  if (token) h["Authorization"] = `Bearer ${token}`;
  else if (API_KEY) h["Authorization"] = `Bearer ${API_KEY}`;
  return h;
}

// ─── Auth ────────────────────────────────────────────────────

export async function signup(
  email: string,
  password: string,
  name: string,
  companyCode: string
): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      email,
      password,
      name,
      company_code: companyCode,
    }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "회원가입 실패");
  }
  return res.json();
}

export async function login(
  email: string,
  password: string
): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || "로그인 실패");
  }
  return res.json();
}

export async function getMe(): Promise<AuthUser> {
  const res = await fetch(`${API_BASE}/auth/me`, {
    headers: getHeaders(),
  });
  if (!res.ok) throw new Error("인증 만료");
  return res.json();
}

// ─── Chat ────────────────────────────────────────────────────

export async function chatSync(
  question: string,
  companyCode: string,
  history: ConversationTurn[]
): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify({
      question,
      company_code: companyCode,
      conversation_history: history,
    }),
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function* chatStream(
  question: string,
  companyCode: string,
  history: ConversationTurn[]
): AsyncGenerator<string> {
  const res = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: getHeaders(),
    body: JSON.stringify({
      question,
      company_code: companyCode,
      conversation_history: history,
    }),
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);

  const reader = res.body?.getReader();
  if (!reader) return;

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data:")) {
        yield line.slice(5).trim();
      }
    }
  }
}

// ─── Chat History ────────────────────────────────────────────

export async function getChatHistory(
  limit = 50,
  offset = 0
): Promise<ChatHistoryItem[]> {
  const res = await fetch(
    `${API_BASE}/chat/history?limit=${limit}&offset=${offset}`,
    { headers: getHeaders() }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

// ─── Knowledge ───────────────────────────────────────────────

export async function ingestFiles(
  files: File[],
  companyCode: string
): Promise<IngestResult> {
  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));

  const authHeaders: Record<string, string> = {};
  const token = getToken();
  if (token) authHeaders["Authorization"] = `Bearer ${token}`;
  else if (API_KEY) authHeaders["Authorization"] = `Bearer ${API_KEY}`;

  const res = await fetch(
    `${API_BASE}/knowledge/ingest/files?company_code=${companyCode}`,
    { method: "POST", headers: authHeaders, body: formData }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function healthCheck(): Promise<boolean> {
  try {
    const res = await fetch(`${API_BASE}/health`);
    return res.ok;
  } catch {
    return false;
  }
}

// ─── Dashboard ───────────────────────────────────────────────

export interface DashboardStats {
  total_questions: number;
  no_result_rate: number;
  total_documents: number;
}

export interface NoResultItem {
  question: string;
  count: number;
}

export async function getDashboardStats(companyCode: string): Promise<DashboardStats> {
  const res = await fetch(
    `${API_BASE}/dashboard/stats?company_code=${encodeURIComponent(companyCode)}`,
    { headers: getHeaders() }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function getNoResultTop(
  companyCode: string,
  days = 7
): Promise<NoResultItem[]> {
  const res = await fetch(
    `${API_BASE}/dashboard/no-result-top?company_code=${encodeURIComponent(companyCode)}&days=${days}`,
    { headers: getHeaders() }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

// ─── Knowledge / Documents ───────────────────────────────────

export interface DocumentItem {
  source: string;
  chunk_count: number;
  indexed_at: string;
}

export async function getDocuments(companyCode: string): Promise<DocumentItem[]> {
  const res = await fetch(
    `${API_BASE}/knowledge/documents?company_code=${encodeURIComponent(companyCode)}`,
    { headers: getHeaders() }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function deleteDocument(companyCode: string, source: string): Promise<void> {
  const res = await fetch(
    `${API_BASE}/knowledge/documents?company_code=${encodeURIComponent(companyCode)}&source=${encodeURIComponent(source)}`,
    { method: "DELETE", headers: getHeaders() }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
}
