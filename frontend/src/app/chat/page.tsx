"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import Sidebar from "@/components/Sidebar";
import ChatMessage from "@/components/ChatMessage";
import ChatInput from "@/components/ChatInput";
import WelcomeScreen from "@/components/WelcomeScreen";
import { chatStream, chatSync, getMe, getToken, clearToken } from "@/lib/api";
import type { Message, ConversationTurn } from "@/types/chat";

interface Session {
  companyCode: string;
  name: string;
}

const CHAT_KEY = "hb_messages";

const CHAT_QUICK_QUESTIONS = [
  { icon: "📄", text: "업로드한 문서의 핵심을 요약해줘" },
  { icon: "🔍", text: "최근에 바뀐 정책이나 규정이 있어?" },
  { icon: "📋", text: "온보딩 절차가 어떻게 돼?" },
  { icon: "💡", text: "이 내용을 쉽게 설명해줘" },
  { icon: "🗂️", text: "관련 문서를 찾아줄 수 있어?" },
  { icon: "✅", text: "체크해야 할 사항들을 정리해줘" },
];

export default function ChatPage() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [indexedFiles, setIndexedFiles] = useState<Record<string, boolean>>({});
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const chatEndRef = useRef<HTMLDivElement>(null);

  // Auth guard — JWT 토큰 검증, 실패 시 sessionStorage 폴백
  useEffect(() => {
    async function checkAuth() {
      const token = getToken();
      if (token) {
        try {
          const user = await getMe();
          setSession({ companyCode: user.company_code, name: user.name });
          return;
        } catch {
          clearToken();
        }
      }
      // JWT 없으면 기존 세션 폴백
      try {
        const raw = sessionStorage.getItem("wb_session");
        if (!raw) { router.replace("/"); return; }
        const parsed: Session = JSON.parse(raw);
        if (!parsed.companyCode || !parsed.name) { router.replace("/"); return; }
        setSession(parsed);
      } catch {
        router.replace("/");
      }
    }
    checkAuth();
  }, [router]);

  // 인증 완료 후 localStorage에서 대화 내역 복원
  useEffect(() => {
    if (!session) return;
    try {
      const saved = localStorage.getItem(CHAT_KEY);
      if (saved) {
        const parsed = JSON.parse(saved) as Message[];
        if (Array.isArray(parsed) && parsed.length > 0) setMessages(parsed);
      }
    } catch { /* ignore */ }
  }, [session]);

  // messages 변경 시 localStorage에 실시간 동기화
  useEffect(() => {
    if (messages.length === 0) return; // 빈 상태로 스토리지를 덮어쓰지 않음
    try {
      localStorage.setItem(CHAT_KEY, JSON.stringify(messages));
    } catch { /* quota exceeded — ignore */ }
  }, [messages]);

  // Sync theme
  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "light" ? "light" : "dark");
  }, []);

  // Auto-scroll
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const toggleTheme = useCallback(() => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try { sessionStorage.setItem("wb_theme", next); } catch { /* ignore */ }
  }, [theme]);

  const handleLogout = useCallback(() => {
    clearToken();
    try {
      sessionStorage.removeItem("wb_session");
      localStorage.removeItem(CHAT_KEY);
    } catch { /* ignore */ }
    router.replace("/");
  }, [router]);

  const handleSend = useCallback(async (question: string, imageData?: string) => {
    if (!session) return;

    const userMsg: Message = { role: "user", content: question, imageData };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);

    const history: ConversationTurn[] = messages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    // Add an empty bot message placeholder
    const botPlaceholder: Message = { role: "assistant", content: "", sources: [] };
    setMessages((prev) => [...prev, botPlaceholder]);

    try {
      let fullAnswer = "";
      for await (const chunk of chatStream(question, session.companyCode, history)) {
        fullAnswer += chunk;
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            ...updated[updated.length - 1],
            content: fullAnswer,
          };
          return updated;
        });
      }
    } catch {
      // Fallback to sync
      try {
        const result = await chatSync(question, session.companyCode, history);
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            role: "assistant",
            content: result.answer,
            sources: result.sources,
            intent: result.intent,
          };
          return updated;
        });
      } catch (err) {
        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            role: "assistant",
            content: `연결 오류가 발생했어요. 잠시 후 다시 시도해주세요.\n\n_${String(err)}_`,
          };
          return updated;
        });
      }
    }

    setIsStreaming(false);
  }, [session, messages]);

  // Loading state while auth check happens
  if (!session) {
    return (
      <div
        style={{
          minHeight: "100vh",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "var(--bg)",
        }}
      >
        <div style={{ display: "flex", gap: 6 }}>
          <span className="bounce-dot" />
          <span className="bounce-dot" />
          <span className="bounce-dot" />
        </div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden", background: "var(--bg)" }}>
      {/* Sidebar */}
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        companyCode={session.companyCode}
        userName={session.name}
        theme={theme}
        onToggleTheme={toggleTheme}
        onClearChat={() => {
            setMessages([]);
            try { localStorage.removeItem(CHAT_KEY); } catch { /* ignore */ }
          }}
        onLogout={handleLogout}
        indexedFiles={indexedFiles}
        onIndexedUpdate={setIndexedFiles}
      />

      {/* Main area */}
      <main
        style={{
          flex: 1,
          display: "flex",
          flexDirection: "column",
          overflow: "hidden",
          background: "var(--bg)",
          minWidth: 0,
        }}
      >
        {/* Top bar */}
        <header
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "12px 20px",
            borderBottom: "1px solid var(--border)",
            background: "var(--bg)",
            flexShrink: 0,
          }}
        >
          {!sidebarOpen && (
            <button
              onClick={() => setSidebarOpen(true)}
              aria-label="사이드바 열기"
              style={{
                width: 36,
                height: 36,
                borderRadius: 10,
                background: "var(--surface)",
                border: "1px solid var(--border)",
                color: "var(--text2)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: "pointer",
                flexShrink: 0,
              }}
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                <line x1="3" y1="6" x2="21" y2="6" />
                <line x1="3" y1="12" x2="21" y2="12" />
                <line x1="3" y1="18" x2="21" y2="18" />
              </svg>
            </button>
          )}
          <div style={{ flex: 1, minWidth: 0 }}>
            <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)" }}>
              WithBuddy 2.0
            </span>
            <span
              style={{
                marginLeft: 10,
                fontSize: "0.75rem",
                color: "var(--text3)",
              }}
            >
              {session.companyCode} · {session.name}
            </span>
          </div>
          {isStreaming && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: "0.75rem",
                color: "var(--accent)",
              }}
            >
              <div style={{ display: "flex", gap: 4 }}>
                <span className="bounce-dot" style={{ width: 5, height: 5 }} />
                <span className="bounce-dot" style={{ width: 5, height: 5 }} />
                <span className="bounce-dot" style={{ width: 5, height: 5 }} />
              </div>
              답변 생성 중
            </div>
          )}
        </header>

        {/* Messages or Welcome */}
        {messages.length === 0 ? (
          <WelcomeScreen userName={session.name} onQuickQuestion={handleSend} />
        ) : (
          <div
            style={{ flex: 1, overflowY: "auto", padding: "8px 0" }}
          >
            <div style={{ maxWidth: 760, margin: "0 auto", padding: "0 16px" }}>
              {messages.map((msg, i) => (
                <ChatMessage key={i} message={msg} isLatest={i === messages.length - 1} />
              ))}
              <div ref={chatEndRef} />
            </div>
          </div>
        )}

        {/* Quick question chips — only shown when there are messages */}
        {messages.length > 0 && !isStreaming && (
          <div
            style={{
              borderTop: "1px solid var(--border)",
              padding: "8px 16px",
              flexShrink: 0,
              overflowX: "auto",
              background: "var(--bg)",
            }}
          >
            <div
              style={{
                display: "flex",
                gap: 8,
                maxWidth: 760,
                margin: "0 auto",
                width: "max-content",
                minWidth: "100%",
              }}
            >
              {CHAT_QUICK_QUESTIONS.map((q, i) => (
                <button
                  key={i}
                  onClick={() => handleSend(q.text)}
                  style={{
                    display: "inline-flex",
                    alignItems: "center",
                    gap: 6,
                    padding: "6px 14px",
                    background: "var(--card)",
                    border: "1px solid var(--border)",
                    borderRadius: 99,
                    fontSize: "0.78rem",
                    color: "var(--text2)",
                    cursor: "pointer",
                    whiteSpace: "nowrap",
                    flexShrink: 0,
                    transition: "border-color 0.15s, color 0.15s, box-shadow 0.15s",
                  }}
                  onMouseEnter={(e) => {
                    const el = e.currentTarget;
                    el.style.borderColor = "var(--accent)";
                    el.style.color = "var(--accent)";
                    el.style.boxShadow = "0 2px 10px var(--glow)";
                  }}
                  onMouseLeave={(e) => {
                    const el = e.currentTarget;
                    el.style.borderColor = "var(--border)";
                    el.style.color = "var(--text2)";
                    el.style.boxShadow = "none";
                  }}
                >
                  <span>{q.icon}</span>
                  {q.text}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Input */}
        <ChatInput onSend={handleSend} disabled={isStreaming} />
      </main>
    </div>
  );
}
