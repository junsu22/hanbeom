export interface ConversationTurn {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  question: string;
  company_code: string;
  conversation_history: ConversationTurn[];
}

export interface Source {
  content: string;
  source: string;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  intent: string;
}

export interface Message {
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  intent?: string;
  imageData?: string; // base64 data URL (user-uploaded image, frontend-only)
}

export interface IngestResult {
  indexed: number;
  skipped: number;
  error?: string;
}

// ─── Auth ────────────────────────────────────────────────────

export interface AuthUser {
  id: number;
  email: string;
  name: string;
  role: string;
  company_id: number;
  company_code: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface ChatHistoryItem {
  id: number;
  question: string;
  answer: string;
  intent: string;
  is_no_result: boolean;
  created_at: string;
}
