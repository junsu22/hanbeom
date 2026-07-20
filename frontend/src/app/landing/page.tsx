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
          사내 지식을
          <br />
          <span style={{ color: "var(--accent)" }}>버디</span>에게 물어보세요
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
          문서를 업로드하면 AI가 내용을 학습하고,
          <br />
          직원들의 질문에 정확한 답변을 실시간으로 제공합니다.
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
          기존 검색으로는 찾을 수 없던 답을, AI가 문서에서 찾아 요약합니다.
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
          5분이면 첫 번째 AI 지식봇이 만들어집니다.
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
          RAG · Multi-Agent · SSE Streaming · LangGraph
        </span>
      </footer>
    </div>
  );
}

const FEATURES = [
  {
    icon: "🔍",
    title: "하이브리드 RAG 검색",
    desc: "키워드(BM25) + 의미(벡터) 검색을 동시에 실행하고 RRF로 병합합니다. 한국어 형태소 분석으로 검색 정확도를 높입니다.",
  },
  {
    icon: "🤖",
    title: "Multi-Agent 오케스트레이션",
    desc: "LangGraph StateGraph가 질문 의도를 자동 분류합니다. 1회 LLM 호출로 Intent와 명확화 질문을 동시에 판별합니다.",
  },
  {
    icon: "🛡️",
    title: "이중 품질 검증",
    desc: "Self-Verifier가 문서 관련성을 판정하고, LLM Judge가 답변의 정확성을 4항목으로 검증합니다. 할루시네이션을 원천 차단합니다.",
  },
  {
    icon: "⚡",
    title: "실시간 SSE 스트리밍",
    desc: "답변이 생성되는 즉시 스트리밍으로 전달합니다. 선행 버퍼로 미답변을 조기 감지하여 불필요한 대기를 제거합니다.",
  },
  {
    icon: "📄",
    title: "다양한 문서 지원",
    desc: "PDF, DOCX, TXT, MD 파일을 드래그앤드롭으로 업로드하면 자동으로 청킹·인덱싱합니다.",
  },
  {
    icon: "🏢",
    title: "멀티테넌트 격리",
    desc: "회사별 문서 공간이 완전히 분리됩니다. 하나의 인프라에서 여러 조직을 독립적으로 운영할 수 있습니다.",
  },
];

const STEPS = [
  {
    title: "문서를 업로드하세요",
    desc: "PDF, DOCX, TXT 등 사내 문서를 드래그앤드롭으로 업로드합니다. 자동으로 청킹·인덱싱됩니다.",
  },
  {
    title: "질문하세요",
    desc: "직원들이 자연어로 질문하면 AI가 문서에서 근거를 찾아 정확한 답변을 실시간으로 제공합니다.",
  },
  {
    title: "대시보드로 관리하세요",
    desc: "미답변 질문을 추적하고, 문서 보강 영역을 파악하여 지식 기반을 지속적으로 개선합니다.",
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
    features: ["문서 무제한", "월 1,000질문", "하이브리드 검색", "LLM Judge 품질 검증", "관리자 대시보드", "Slack 알림"],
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
