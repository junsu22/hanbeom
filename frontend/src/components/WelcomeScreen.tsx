"use client";

import Image from "next/image";

interface Props {
  userName: string;
  onQuickQuestion: (q: string) => void;
}

const QUICK_QUESTIONS = [
  { icon: "📄", text: "업로드한 문서의 핵심을 요약해줘" },
  { icon: "🔍", text: "최근에 바뀐 정책이나 규정이 있어?" },
  { icon: "📋", text: "온보딩 절차가 어떻게 돼?" },
  { icon: "💡", text: "이 내용을 쉽게 설명해줘" },
  { icon: "🗂️", text: "관련 문서를 찾아줄 수 있어?" },
  { icon: "✅", text: "체크해야 할 사항들을 정리해줘" },
];

export default function WelcomeScreen({ userName, onQuickQuestion }: Props) {
  const greeting = getGreeting();

  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "32px 24px",
        overflowY: "auto",
      }}
    >
      {/* Buddy mascot card */}
      <div
        className="animate-fade-in"
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 16,
          marginBottom: 32,
        }}
      >
        <div
          style={{
            position: "relative",
            display: "inline-flex",
          }}
        >
          <div
            style={{
              width: 100,
              height: 100,
              borderRadius: 24,
              overflow: "hidden",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              boxShadow: "0 8px 32px var(--shadow)",
              display: "flex",
              alignItems: "flex-start",
              justifyContent: "center",
            }}
          >
            <Image
              src="/buddy.png"
              alt="Buddy 마스코트"
              width={100}
              height={100}
              className="buddy-img"
              priority
              style={{ objectFit: "cover", objectPosition: "top" }}
            />
          </div>
          {/* Status dot */}
          <div
            style={{
              position: "absolute",
              bottom: 6,
              right: 6,
              width: 12,
              height: 12,
              borderRadius: "50%",
              background: "var(--green)",
              border: "2px solid var(--bg)",
            }}
          />
        </div>

        {/* Greeting bubble */}
        <div
          style={{
            background: "var(--card)",
            border: "1px solid var(--border)",
            borderRadius: "4px 16px 16px 16px",
            padding: "12px 18px",
            maxWidth: 300,
            textAlign: "center",
            boxShadow: "0 4px 16px var(--shadow)",
          }}
        >
          <p
            style={{
              fontSize: "0.9375rem",
              fontWeight: 700,
              color: "var(--text)",
              marginBottom: 4,
            }}
          >
            {greeting}, {userName}님!
          </p>
          <p style={{ fontSize: "0.8125rem", color: "var(--text2)", lineHeight: 1.5 }}>
            저는 <span style={{ color: "var(--accent)", fontWeight: 600 }}>버디</span>예요.
            <br />
            문서에 대해 무엇이든 물어보세요.
          </p>
        </div>
      </div>

      {/* Quick question cards */}
      <div
        className="animate-fade-in"
        style={{
          width: "100%",
          maxWidth: 600,
          animationDelay: "0.1s",
        }}
      >
        <p
          style={{
            fontSize: "0.75rem",
            fontWeight: 600,
            color: "var(--text3)",
            textAlign: "center",
            letterSpacing: "0.06em",
            textTransform: "uppercase",
            marginBottom: 12,
          }}
        >
          빠른 질문
        </p>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
            gap: 8,
          }}
        >
          {QUICK_QUESTIONS.map((q, i) => (
            <button
              key={i}
              onClick={() => onQuickQuestion(q.text)}
              style={{
                display: "flex",
                alignItems: "flex-start",
                gap: 10,
                padding: "12px 14px",
                background: "var(--card)",
                border: "1px solid var(--border)",
                borderRadius: 14,
                cursor: "pointer",
                textAlign: "left",
                color: "var(--text2)",
                fontSize: "0.8125rem",
                lineHeight: 1.4,
                transition: "border-color 0.15s, color 0.15s, box-shadow 0.15s, transform 0.1s",
                boxShadow: "0 2px 8px var(--shadow)",
                animationDelay: `${0.05 * i}s`,
              }}
              onMouseEnter={(e) => {
                const el = e.currentTarget;
                el.style.borderColor = "var(--accent)";
                el.style.color = "var(--text)";
                el.style.boxShadow = "0 4px 16px var(--glow)";
              }}
              onMouseLeave={(e) => {
                const el = e.currentTarget;
                el.style.borderColor = "var(--border)";
                el.style.color = "var(--text2)";
                el.style.boxShadow = "0 2px 8px var(--shadow)";
              }}
              onMouseDown={(e) => {
                (e.currentTarget as HTMLButtonElement).style.transform = "scale(0.97)";
              }}
              onMouseUp={(e) => {
                (e.currentTarget as HTMLButtonElement).style.transform = "scale(1)";
              }}
            >
              <span style={{ fontSize: "1rem", flexShrink: 0, marginTop: 1 }}>{q.icon}</span>
              <span>{q.text}</span>
            </button>
          ))}
        </div>
      </div>

      <p
        className="animate-fade-in"
        style={{
          marginTop: 28,
          fontSize: "0.75rem",
          color: "var(--text3)",
          textAlign: "center",
          lineHeight: 1.6,
          animationDelay: "0.2s",
        }}
      >
        문서를 인덱싱하면 더 정확한 답변을 드릴 수 있어요.
        <br />
        왼쪽 사이드바에서 파일을 업로드해보세요.
      </p>
    </div>
  );
}

function getGreeting(): string {
  const h = new Date().getHours();
  if (h < 6)  return "안녕하세요";
  if (h < 12) return "좋은 아침이에요";
  if (h < 17) return "안녕하세요";
  if (h < 21) return "좋은 저녁이에요";
  return "안녕하세요";
}
