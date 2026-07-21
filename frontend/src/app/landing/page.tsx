"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

export default function LandingPage() {
  const router = useRouter();
  const [theme, setTheme] = useState<"dark" | "light">("dark");

  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "light" ? "light" : "dark");
  }, []);

  return (
    <div style={{ background: "var(--bg)", color: "var(--text)", minHeight: "100vh" }}>
      {/* ── Nav ── */}
      <nav
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "16px 40px",
          borderBottom: "1px solid var(--border)",
          background: "var(--bg2)",
          position: "sticky",
          top: 0,
          zIndex: 100,
          backdropFilter: "blur(12px)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 32, height: 32, borderRadius: 8, overflow: "hidden", border: "1px solid var(--border)" }}>
            <Image src="/buddy.png" alt="Buddy" width={32} height={44} className="buddy-img" style={{ width: 32, height: 44, objectFit: "cover", objectPosition: "top" }} />
          </div>
          <span style={{ fontWeight: 700, fontSize: "1.1rem" }}>WithBuddy 2.0</span>
        </div>
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          <button
            onClick={() => router.push("/")}
            style={{
              padding: "8px 20px",
              borderRadius: 10,
              background: "transparent",
              border: "1px solid var(--border)",
              color: "var(--text2)",
              fontSize: "0.875rem",
              cursor: "pointer",
              transition: "all 0.15s",
            }}
          >
            로그인
          </button>
          <button
            onClick={() => router.push("/")}
            className="btn-primary"
            style={{ padding: "8px 20px", borderRadius: 10 }}
          >
            무료로 시작하기
          </button>
        </div>
      </nav>

      {/* ── Hero ── */}
      <section
        style={{
          textAlign: "center",
          padding: "80px 24px 60px",
          position: "relative",
          overflow: "hidden",
        }}
      >
        {/* Glow */}
        <div
          aria-hidden
          style={{
            position: "absolute",
            top: "-200px",
            left: "50%",
            transform: "translateX(-50%)",
            width: 600,
            height: 600,
            borderRadius: "50%",
            background: "radial-gradient(circle, var(--glow) 0%, transparent 70%)",
            pointerEvents: "none",
          }}
        />

        {/* Award badge */}
        <div
          className="animate-fade-in"
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            padding: "6px 16px",
            borderRadius: 99,
            background: "color-mix(in srgb, var(--yellow) 12%, transparent)",
            border: "1px solid color-mix(in srgb, var(--yellow) 30%, transparent)",
            color: "var(--yellow)",
            fontSize: "0.85rem",
            fontWeight: 600,
            marginBottom: 24,
          }}
        >
          🏆 2등 수상작
        </div>

        {/* Mascot */}
        <div className="animate-fade-in" style={{ marginBottom: 24 }}>
          <div
            style={{
              width: 120,
              height: 120,
              margin: "0 auto",
              borderRadius: 28,
              overflow: "hidden",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              boxShadow: "0 12px 48px var(--shadow2)",
            }}
          >
            <Image
              src="/buddy.png"
              alt="Buddy"
              width={120}
              height={120}
              className="buddy-img"
              priority
              style={{ objectFit: "cover", objectPosition: "top" }}
            />
          </div>
        </div>

        <h1
          className="animate-fade-in"
          style={{
            fontSize: "3rem",
            fontWeight: 800,
            lineHeight: 1.15,
            letterSpacing: "-0.03em",
            marginBottom: 16,
            maxWidth: 600,
            margin: "0 auto 16px",
          }}
        >
          슬랙에서 물어보면
          <br />
          <span style={{ color: "var(--accent)" }}>AI</span>가 답해드려요
        </h1>

        <p
          className="animate-fade-in"
          style={{
            fontSize: "1.15rem",
            color: "var(--text2)",
            lineHeight: 1.7,
            maxWidth: 520,
            margin: "0 auto 32px",
          }}
        >
          별도 앱 필요 없이 슬랙에서 바로,
          <br />
          사내 문서 기반으로 정확한 답변을 실시간으로 제공합니다.
        </p>

        <div className="animate-fade-in" style={{ display: "flex", gap: 12, justifyContent: "center", flexWrap: "wrap" }}>
          <button
            onClick={() => router.push("/")}
            className="btn-primary"
            style={{ padding: "14px 32px", fontSize: "1rem", borderRadius: 14 }}
          >
            무료로 시작하기 →
          </button>
          <button
            onClick={() => {
              document.getElementById("features")?.scrollIntoView({ behavior: "smooth" });
            }}
            style={{
              padding: "14px 32px",
              fontSize: "1rem",
              borderRadius: 14,
              background: "var(--surface)",
              border: "1px solid var(--border)",
              color: "var(--text)",
              cursor: "pointer",
              transition: "all 0.15s",
            }}
          >
            기능 살펴보기
          </button>
        </div>
      </section>

      {/* ── Features ── */}
      <section
        id="features"
        style={{
          padding: "80px 24px",
          maxWidth: 1000,
          margin: "0 auto",
        }}
      >
        <h2 style={{ textAlign: "center", fontSize: "2rem", fontWeight: 700, marginBottom: 8 }}>
          왜 WithBuddy인가?
        </h2>
        <p style={{ textAlign: "center", color: "var(--text2)", marginBottom: 48 }}>
          슬랙에서 바로 쓰는 사내 지식 AI
        </p>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
            gap: 20,
          }}
        >
          {FEATURES.map((f, i) => (
            <div
              key={i}
              className="card animate-fade-in"
              style={{
                padding: "28px 24px",
                animationDelay: `${i * 0.08}s`,
              }}
            >
              <div style={{ fontSize: "2rem", marginBottom: 12 }}>{f.icon}</div>
              <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: 8, color: "var(--text)" }}>
                {f.title}
              </h3>
              <p style={{ fontSize: "0.9rem", color: "var(--text2)", lineHeight: 1.6 }}>
                {f.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* ── How it works ── */}
      <section
        style={{
          padding: "80px 24px",
          background: "var(--bg2)",
          borderTop: "1px solid var(--border)",
          borderBottom: "1px solid var(--border)",
        }}
      >
        <div style={{ maxWidth: 800, margin: "0 auto" }}>
          <h2 style={{ textAlign: "center", fontSize: "2rem", fontWeight: 700, marginBottom: 48 }}>
            3단계로 시작하세요
          </h2>

          <div style={{ display: "flex", flexDirection: "column", gap: 32 }}>
            {STEPS.map((s, i) => (
              <div
                key={i}
                className="animate-fade-in"
                style={{
                  display: "flex",
                  gap: 20,
                  alignItems: "flex-start",
                  animationDelay: `${i * 0.1}s`,
                }}
              >
                <div
                  style={{
                    width: 48,
                    height: 48,
                    borderRadius: 14,
                    background: "var(--accent)",
                    color: "#fff",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontSize: "1.25rem",
                    fontWeight: 800,
                    flexShrink: 0,
                  }}
                >
                  {i + 1}
                </div>
                <div>
                  <h3 style={{ fontSize: "1.1rem", fontWeight: 700, marginBottom: 4 }}>{s.title}</h3>
                  <p style={{ fontSize: "0.9rem", color: "var(--text2)", lineHeight: 1.6 }}>{s.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Pricing ── */}
      <section style={{ padding: "80px 24px", maxWidth: 1000, margin: "0 auto" }}>
        <h2 style={{ textAlign: "center", fontSize: "2rem", fontWeight: 700, marginBottom: 8 }}>
          요금제
        </h2>
        <p style={{ textAlign: "center", color: "var(--text2)", marginBottom: 48 }}>
          팀 규모에 맞게 선택하세요.
        </p>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
            gap: 20,
            alignItems: "start",
          }}
        >
          {PLANS.map((plan, i) => (
            <div
              key={i}
              className="card animate-fade-in"
              style={{
                padding: "32px 24px",
                position: "relative",
                border: plan.highlight ? "2px solid var(--accent)" : undefined,
                animationDelay: `${i * 0.08}s`,
              }}
            >
              {plan.highlight && (
                <div
                  style={{
                    position: "absolute",
                    top: -12,
                    left: "50%",
                    transform: "translateX(-50%)",
                    padding: "3px 14px",
                    borderRadius: 99,
                    background: "var(--accent)",
                    color: "#fff",
                    fontSize: "0.75rem",
                    fontWeight: 600,
                  }}
                >
                  추천
                </div>
              )}
              <h3 style={{ fontSize: "1.2rem", fontWeight: 700, marginBottom: 4 }}>{plan.name}</h3>
              <div style={{ marginBottom: 16 }}>
                <span style={{ fontSize: "2.5rem", fontWeight: 800 }}>{plan.price}</span>
                {plan.period && <span style={{ color: "var(--text3)", fontSize: "0.9rem" }}>{plan.period}</span>}
              </div>
              <p style={{ fontSize: "0.85rem", color: "var(--text2)", marginBottom: 20, lineHeight: 1.5 }}>
                {plan.desc}
              </p>
              <ul style={{ listStyle: "none", padding: 0, margin: "0 0 24px", display: "flex", flexDirection: "column", gap: 8 }}>
                {plan.features.map((f, j) => (
                  <li key={j} style={{ fontSize: "0.85rem", color: "var(--text2)", display: "flex", alignItems: "center", gap: 8 }}>
                    <span style={{ color: "var(--green)", fontWeight: 700 }}>✓</span> {f}
                  </li>
                ))}
              </ul>
              <button
                onClick={() => router.push("/")}
                style={{
                  width: "100%",
                  padding: "12px",
                  borderRadius: 12,
                  border: plan.highlight ? "none" : "1px solid var(--border)",
                  background: plan.highlight ? "var(--accent)" : "var(--surface)",
                  color: plan.highlight ? "#fff" : "var(--text)",
                  fontSize: "0.9rem",
                  fontWeight: 600,
                  cursor: "pointer",
                  transition: "all 0.15s",
                }}
              >
                {plan.cta}
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* ── CTA ── */}
      <section
        style={{
          padding: "80px 24px",
          textAlign: "center",
          background: "var(--bg2)",
          borderTop: "1px solid var(--border)",
        }}
      >
        <div style={{ width: 80, height: 80, margin: "0 auto 20px", borderRadius: 20, overflow: "hidden", background: "var(--surface)", border: "1px solid var(--border)" }}>
          <Image src="/buddy.png" alt="Buddy" width={80} height={80} className="buddy-img" style={{ objectFit: "cover", objectPosition: "top" }} />
        </div>
        <h2 style={{ fontSize: "2rem", fontWeight: 700, marginBottom: 12 }}>
          지금 바로 시작하세요
        </h2>
        <p style={{ color: "var(--text2)", marginBottom: 28, fontSize: "1.05rem" }}>
          5분이면 슬랙에서 AI 답변을 받을 수 있습니다.
        </p>
        <button
          onClick={() => router.push("/")}
          className="btn-primary"
          style={{ padding: "16px 40px", fontSize: "1.05rem", borderRadius: 14 }}
        >
          무료로 시작하기 →
        </button>
      </section>

      {/* ── Footer ── */}
      <footer
        style={{
          padding: "24px 40px",
          borderTop: "1px solid var(--border)",
          background: "var(--bg3)",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <span style={{ fontSize: "0.8rem", color: "var(--text3)" }}>
          © 2026 WithBuddy. All rights reserved.
        </span>
        <span style={{ fontSize: "0.8rem", color: "var(--text3)" }}>
          Slack Bot · RAG · Real-time · 한국어 특화
        </span>
      </footer>
    </div>
  );
}

const FEATURES = [
  {
    icon: "💬",
    title: "슬랙에서 바로 질문",
    desc: "별도 앱 설치 없이 슬랙에서 @WithBuddy 멘션하면 바로 답변합니다. 직원들이 이미 쓰는 채널에서 그대로 사용하세요.",
  },
  {
    icon: "📚",
    title: "사내 문서 기반 정확한 답변",
    desc: "회사 규정, 매뉴얼에서 근거를 찾아 답변합니다. 출처가 없는 내용은 답변하지 않아 할루시네이션을 차단합니다.",
  },
  {
    icon: "🙋",
    title: "신입 온보딩 자동화",
    desc: "반복되는 질문을 AI가 대신 답변합니다. HR·총무 업무 부담을 줄이고 신입이 스스로 궁금증을 해결할 수 있습니다.",
  },
  {
    icon: "⚡",
    title: "5분 만에 설정 완료",
    desc: "사내 문서를 업로드하고 슬랙 워크스페이스에 연동하면 바로 시작입니다. 복잡한 설정이 필요 없습니다.",
  },
  {
    icon: "🔔",
    title: "미답변 자동 알림",
    desc: "AI가 답변하지 못한 질문은 담당자에게 슬랙으로 자동 알림을 보냅니다. 놓치는 질문이 없습니다.",
  },
  {
    icon: "🏢",
    title: "회사별 독립 공간",
    desc: "문서와 데이터가 회사별로 완전히 분리됩니다. 다른 회사의 정보가 섞일 걱정 없이 안심하고 사용하세요.",
  },
];

const STEPS = [
  {
    title: "사내 문서를 업로드하세요",
    desc: "PDF, DOCX 등 사내 규정·매뉴얼을 업로드하면 AI가 자동으로 학습합니다. 드래그앤드롭으로 간단하게.",
  },
  {
    title: "슬랙에 WithBuddy를 추가하세요",
    desc: "워크스페이스에 봇을 추가하면 바로 연동 완료입니다. 채널 초대 한 번으로 모든 직원이 사용할 수 있습니다.",
  },
  {
    title: "슬랙에서 질문하세요",
    desc: "@WithBuddy 연차 며칠이야? 처럼 질문하면 바로 답변합니다. 직원들이 새로운 앱을 배울 필요가 없습니다.",
  },
];

const PLANS = [
  {
    name: "Free",
    price: "₩0",
    period: "",
    desc: "소규모 팀에서 바로 시작하세요.",
    features: ["문서 3개", "월 50질문", "기본 RAG 검색", "SSE 스트리밍"],
    cta: "무료로 시작하기",
    highlight: false,
  },
  {
    name: "Pro",
    price: "₩50,000",
    period: " /월",
    desc: "성장하는 팀을 위한 플랜.",
    features: ["문서 무제한", "월 1,000질문", "하이브리드 검색", "LLM Judge 품질 검증", "관리자 대시보드", "슬랙 봇 연동"],
    cta: "Pro 시작하기",
    highlight: true,
  },
  {
    name: "Business",
    price: "₩150,000",
    period: " /월",
    desc: "대규모 조직을 위한 엔터프라이즈.",
    features: ["모든 Pro 기능", "멀티테넌트", "Self-Hosted 옵션", "LangSmith 모니터링", "전담 지원", "SLA 보장"],
    cta: "문의하기",
    highlight: false,
  },
];
