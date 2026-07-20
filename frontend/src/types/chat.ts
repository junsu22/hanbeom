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
}

export interface IngestResult {
  indexed: number;
  skipped: number;
  error?: string;
}
