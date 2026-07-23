"use client";

import { useState, useEffect, FormEvent } from "react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { login, signup, setToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "signup">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [companyCode, setCompanyCode] = useState("");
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

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");

    const trimmedEmail = email.trim();
    const trimmedName = name.trim();
    const trimmedCode = companyCode.trim();

    if (!trimmedEmail) { setError("이메일을 입력해주세요."); return; }
    if (!password) { setError("비밀번호를 입력해주세요."); return; }
    if (mode === "signup" && !trimmedName) { setError("이름을 입력해주세요."); return; }
    if (mode === "signup" && !trimmedCode) { setError("회사 코드를 입력해주세요."); return; }

    setLoading(true);
    try {
      const result = mode === "login"
        ? await login(trimmedEmail, password)
        : await signup(trimmedEmail, password, trimmedName, trimmedCode);

      setToken(result.access_token);
      sessionStorage.setItem(
        "wb_session",
        JSON.stringify({ companyCode: result.user.company_code, name: result.user.name })
      );
      router.push("/chat");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "오류가 발생했습니다. 다시 시도해주세요.";
      setError(msg);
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
              src="/buddy2.png"
              alt="WithBuddy"
              width={36}
              height={36}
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
              src="/buddy2.png"
              alt="Buddy 마스코트"
              width={120}
              height={120}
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
              src="/buddy2.png"
              alt="WithBuddy"
              width={32}
              height={32}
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
                {mode === "login" ? "로그인" : "회원가입"}
              </h2>
              <p style={{ fontSize: "0.875rem", color: "var(--text2)" }}>
                {mode === "login"
                  ? "이메일과 비밀번호를 입력해주세요."
                  : "계정 정보를 입력하고 시작하세요."}
              </p>
            </div>

            <form onSubmit={handleSubmit} noValidate style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
              {/* Email */}
              <div>
                <label
                  htmlFor="email"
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
                  이메일
                </label>
                <input
                  id="email"
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@company.com"
                  autoComplete="email"
                  className="input-base"
                  disabled={loading}
                />
              </div>

              {/* Password */}
              <div>
                <label
                  htmlFor="password"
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
                  비밀번호
                </label>
                <input
                  id="password"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  className="input-base"
                  disabled={loading}
                />
              </div>

              {/* Signup-only fields */}
              {mode === "signup" && (
                <>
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
                </>
              )}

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
                {loading
                  ? (mode === "login" ? "로그인 중..." : "가입 중...")
                  : (mode === "login" ? "로그인 →" : "회원가입 →")}
              </button>
            </form>

            {/* Mode toggle */}
            <p
              style={{
                marginTop: "1.25rem",
                fontSize: "0.8125rem",
                color: "var(--text2)",
                textAlign: "center",
              }}
            >
              {mode === "login" ? "계정이 없으신가요?" : "이미 계정이 있으신가요?"}{" "}
              <button
                type="button"
                onClick={() => { setMode(mode === "login" ? "signup" : "login"); setError(""); }}
                style={{
                  background: "none",
                  border: "none",
                  padding: 0,
                  cursor: "pointer",
                  color: "var(--accent)",
                  fontWeight: 600,
                  fontSize: "inherit",
                }}
              >
                {mode === "login" ? "회원가입" : "로그인"}
              </button>
            </p>

            <p
              style={{
                marginTop: "0.75rem",
                fontSize: "0.75rem",
                color: "var(--text3)",
                textAlign: "center",
                lineHeight: 1.5,
              }}
            >
              로그인 정보는 안전하게 암호화되어 저장됩니다
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
