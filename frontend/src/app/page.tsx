"use client";

import { useState, useEffect, FormEvent } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";

export default function LoginPage() {
  const router = useRouter();
  const [companyCode, setCompanyCode] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">("dark");

  // Redirect if already logged in
  useEffect(() => {
    try {
      const session = sessionStorage.getItem("wb_session");
      if (session) router.replace("/chat");
    } catch {
      /* ignore */
    }
  }, [router]);

  // Sync theme state with document attribute
  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "light" ? "light" : "dark");
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try {
      sessionStorage.setItem("wb_theme", next);
    } catch {
      /* ignore */
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError("");

    const code = companyCode.trim();
    const userName = name.trim();

    if (!code) { setError("회사 코드를 입력해주세요."); return; }
    if (!userName) { setError("이름을 입력해주세요."); return; }

    setLoading(true);
    try {
      sessionStorage.setItem(
        "wb_session",
        JSON.stringify({ companyCode: code, name: userName })
      );
      router.push("/chat");
    } catch {
      setError("로그인 중 오류가 발생했습니다. 다시 시도해주세요.");
      setLoading(false);
    }
  };

  return (
    <div
      className="min-h-screen flex"
      style={{ background: "var(--bg)" }}
    >
      {/* ── Left panel: landing ── */}
      <div
        className="hidden lg:flex flex-col justify-between w-[52%] p-12 relative overflow-hidden"
        style={{
          background: "var(--bg2)",
          borderRight: "1px solid var(--border)",
        }}
      >
        {/* Background decoration */}
        <div
          aria-hidden
          style={{
            position: "absolute",
            top: "-120px",
            right: "-120px",
            width: "480px",
            height: "480px",
            borderRadius: "50%",
            background:
              "radial-gradient(circle, var(--glow) 0%, transparent 70%)",
            pointerEvents: "none",
          }}
        />
        <div
          aria-hidden
          style={{
            position: "absolute",
            bottom: "-80px",
            left: "-80px",
            width: "320px",
            height: "320px",
            borderRadius: "50%",
            background:
              "radial-gradient(circle, var(--glow) 0%, transparent 70%)",
            pointerEvents: "none",
          }}
        />

        {/* Logo row */}
        <div className="flex items-center gap-3 animate-fade-in">
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              overflow: "hidden",
              flexShrink: 0,
              border: "1px solid var(--border)",
            }}
          >
            <Image
              src="/buddy.png"
              alt="WithBuddy"
              width={36}
              height={50}
              className="buddy-img"
              style={{ width: 36, height: 50, objectFit: "cover", objectPosition: "top" }}
              priority
            />
          </div>
          <span
            style={{
              fontSize: "1.125rem",
              fontWeight: 700,
              color: "var(--text)",
              letterSpacing: "-0.01em",
            }}
          >
            WithBuddy 2.0
          </span>
        </div>

        {/* Center hero */}
        <div className="flex flex-col items-start gap-8 animate-slide-in-left" style={{ animationDelay: "0.1s" }}>
          {/* Buddy mascot */}
          <div
            style={{
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 24,
              padding: "28px 32px",
              display: "inline-flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 16,
              boxShadow: "0 8px 40px var(--shadow)",
            }}
          >
            <Image
              src="/buddy.png"
              alt="Buddy 마스코트"
              width={120}
              height={120}
              className="buddy-img"
              priority
            />
            <div
              style={{
                background: "var(--bg)",
                border: "1px solid var(--border)",
                borderRadius: 12,
                padding: "10px 16px",
                fontSize: "0.8125rem",
                color: "var(--text2)",
                maxWidth: 220,
                textAlign: "center",
                lineHeight: 1.5,
              }}
            >
              안녕하세요! 저는 버디예요.
              <br />
              <span style={{ color: "var(--accent)" }}>무엇이든 물어보세요!</span>
            </div>
          </div>

          {/* Headline */}
          <div>
            <h1
              style={{
                fontSize: "2.25rem",
                fontWeight: 800,
                color: "var(--text)",
                lineHeight: 1.15,
                letterSpacing: "-0.02em",
                marginBottom: 12,
              }}
            >
              사내 지식을
              <br />
              <span style={{ color: "var(--accent)" }}>버디</span>에게
              물어보세요
            </h1>
            <p style={{ fontSize: "1rem", color: "var(--text2)", lineHeight: 1.65 }}>
              문서, 노션, 이미지 — 어떤 형태든
              <br />
              빠르게 검색하고 답을 찾아드려요.
            </p>
          </div>

          {/* Feature chips */}
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {[
              { icon: "📄", label: "PDF / DOCX / TXT" },
              { icon: "🔍", label: "RAG 기반 검색" },
              { icon: "💬", label: "실시간 스트리밍" },
              { icon: "🛡️", label: "품질 검증 (LLM Judge)" },
            ].map((f) => (
              <span
                key={f.label}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "5px 12px",
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  borderRadius: 99,
                  fontSize: "0.8rem",
                  color: "var(--text2)",
                }}
              >
                <span>{f.icon}</span>
                {f.label}
              </span>
            ))}
          </div>
        </div>

        {/* Footer */}
        <p
          style={{ fontSize: "0.75rem", color: "var(--text3)" }}
          className="animate-fade-in"
        >
          WithBuddy 2.0 · RAG · Multi-Agent
        </p>
      </div>

      {/* ── Right panel: login form ── */}
      <div className="flex-1 flex flex-col items-center justify-center px-6 py-12 relative">
        {/* Theme toggle — top right */}
        <button
          onClick={toggleTheme}
          aria-label="테마 전환"
          style={{
            position: "absolute",
            top: 20,
            right: 20,
            width: 40,
            height: 40,
            borderRadius: 12,
            background: "var(--surface)",
            border: "1px solid var(--border)",
            color: "var(--text2)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            cursor: "pointer",
            fontSize: "1.1rem",
            transition: "background 0.15s ease, border-color 0.15s ease",
          }}
        >
          {theme === "dark" ? "☀️" : "🌙"}
        </button>

        {/* Mobile logo */}
        <div className="flex lg:hidden items-center gap-2 mb-8 animate-fade-in">
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 8,
              overflow: "hidden",
              flexShrink: 0,
            }}
          >
            <Image
              src="/buddy.png"
              alt="WithBuddy"
              width={32}
              height={44}
              className="buddy-img"
              style={{ width: 32, height: 44, objectFit: "cover", objectPosition: "top" }}
              priority
            />
          </div>
          <span style={{ fontSize: "1.125rem", fontWeight: 700, color: "var(--text)" }}>
            WithBuddy 2.0
          </span>
        </div>

        {/* Card */}
        <div
          className="w-full animate-slide-in-right"
          style={{ maxWidth: 400, animationDelay: "0.05s" }}
        >
          <div
            style={{
              background: "var(--card)",
              border: "1px solid var(--border)",
              borderRadius: 20,
              padding: "2.25rem",
              boxShadow: "0 8px 40px var(--shadow)",
            }}
          >
            <div style={{ marginBottom: "1.75rem" }}>
              <h2
                style={{
                  fontSize: "1.5rem",
                  fontWeight: 800,
                  color: "var(--text)",
                  letterSpacing: "-0.02em",
                  marginBottom: 6,
                }}
              >
                시작하기
              </h2>
              <p style={{ fontSize: "0.875rem", color: "var(--text2)" }}>
                조직 코드와 이름을 입력하면 바로 시작돼요.
              </p>
            </div>

            <form onSubmit={handleSubmit} noValidate style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
              {/* Company code */}
              <div>
                <label
                  htmlFor="company-code"
                  style={{
                    display: "block",
                    fontSize: "0.8rem",
                    fontWeight: 600,
                    color: "var(--text2)",
                    marginBottom: 6,
                    letterSpacing: "0.02em",
                    textTransform: "uppercase",
                  }}
                >
                  회사 코드
                </label>
                <input
                  id="company-code"
                  type="text"
                  value={companyCode}
                  onChange={(e) => setCompanyCode(e.target.value)}
                  placeholder="예: acme, kakao, naver"
                  autoComplete="organization"
                  className="input-base"
                  disabled={loading}
                />
              </div>

              {/* Name */}
              <div>
                <label
                  htmlFor="name"
                  style={{
                    display: "block",
                    fontSize: "0.8rem",
                    fontWeight: 600,
                    color: "var(--text2)",
                    marginBottom: 6,
                    letterSpacing: "0.02em",
                    textTransform: "uppercase",
                  }}
                >
                  이름
                </label>
                <input
                  id="name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="홍길동"
                  autoComplete="name"
                  className="input-base"
                  disabled={loading}
                />
              </div>

              {/* Error */}
              {error && (
                <div
                  role="alert"
                  style={{
                    background: "color-mix(in srgb, var(--red) 12%, transparent)",
                    border: "1px solid color-mix(in srgb, var(--red) 30%, transparent)",
                    borderRadius: 10,
                    padding: "10px 14px",
                    fontSize: "0.8125rem",
                    color: "var(--red)",
                  }}
                >
                  {error}
                </div>
              )}

              {/* Submit */}
              <button
                type="submit"
                disabled={loading}
                className="btn-primary"
                style={{ marginTop: 4, width: "100%", padding: "0.75rem" }}
              >
                {loading ? "접속 중..." : "버디와 대화 시작하기 →"}
              </button>
            </form>

            <p
              style={{
                marginTop: "1.25rem",
                fontSize: "0.75rem",
                color: "var(--text3)",
                textAlign: "center",
                lineHeight: 1.5,
              }}
            >
              로그인 정보는 이 브라우저 세션에만 저장되며
              <br />
              서버로 전송되지 않습니다.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
