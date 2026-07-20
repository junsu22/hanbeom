import type { ChatResponse, IngestResult, ConversationTurn } from "@/types/chat";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY || "";

const headers: Record<string, string> = {
  "Content-Type": "application/json",
  ...(API_KEY ? { Authorization: `Bearer ${API_KEY}` } : {}),
};

export async function chatSync(
  question: string,
  companyCode: string,
  history: ConversationTurn[]
): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers,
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
    headers,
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

export async function ingestFiles(
  files: File[],
  companyCode: string
): Promise<IngestResult> {
  const formData = new FormData();
  files.forEach((f) => formData.append("files", f));

  const authHeaders: Record<string, string> = API_KEY
    ? { Authorization: `Bearer ${API_KEY}` }
    : {};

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
    { headers }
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
    { headers }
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
    { headers }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export async function deleteDocument(companyCode: string, source: string): Promise<void> {
  const res = await fetch(
    `${API_BASE}/knowledge/documents?company_code=${encodeURIComponent(companyCode)}&source=${encodeURIComponent(source)}`,
    { method: "DELETE", headers }
  );
  if (!res.ok) throw new Error(`API error: ${res.status}`);
}
