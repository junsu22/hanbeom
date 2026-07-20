"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import Sidebar from "@/components/Sidebar";
import { getDashboardStats, getNoResultTop } from "@/lib/api";
import type { DashboardStats, NoResultItem } from "@/lib/api";

interface Session {
  companyCode: string;
  name: string;
}

export default function AdminDashboardPage() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [noResultTop, setNoResultTop] = useState<NoResultItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [indexedFiles, setIndexedFiles] = useState<Record<string, boolean>>({});

  // Auth guard
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem("wb_session");
      if (!raw) { router.replace("/"); return; }
      const parsed: Session = JSON.parse(raw);
      if (!parsed.companyCode || !parsed.name) { router.replace("/"); return; }
      setSession(parsed);
    } catch {
      router.replace("/");
    }
  }, [router]);

  // Sync theme
  useEffect(() => {
    const current = document.documentElement.getAttribute("data-theme");
    setTheme(current === "light" ? "light" : "dark");
  }, []);

  // Fetch dashboard data
  useEffect(() => {
    if (!session) return;
    let cancelled = false;

    async function fetchData() {
      setLoading(true);
      setError(null);
      try {
        const [s, top] = await Promise.all([
          getDashboardStats(session!.companyCode),
          getNoResultTop(session!.companyCode, 7),
        ]);
        if (!cancelled) {
          setStats(s);
          setNoResultTop(top);
        }
      } catch (e) {
        if (!cancelled) setError(String(e));
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    fetchData();
    return () => { cancelled = true; };
  }, [session]);

  const toggleTheme = useCallback(() => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    try { sessionStorage.setItem("wb_theme", next); } catch { /* ignore */ }
  }, [theme]);

  const handleLogout = useCallback(() => {
    try { sessionStorage.removeItem("wb_session"); } catch { /* ignore */ }
    router.replace("/");
  }, [router]);

  if (!session) {
    return (
      <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "var(--bg)" }}>
        <div style={{ display: "flex", gap: 6 }}>
          <span className="bounce-dot" />
          <span className="bounce-dot" />
          <span className="bounce-dot" />
        </div>
      </div>
    );
  }

  const maxCount = noResultTop.length > 0 ? Math.max(...noResultTop.map((n) => n.count)) : 1;

  const analysisText = () => {
    if (!stats) return "";
    const rate = stats.no_result_rate;
    if (rate === 0) return "미답변 질문이 없습니다. 문서 커버리지가 우수합니다.";
    if (rate < 5) return `미답변율이 ${rate.toFixed(1)}%로 양호합니다. 현재 수준을 유지해주세요.`;
    if (rate < 15) return `미답변율이 ${rate.toFixed(1)}%입니다. 일부 영역에 문서 보강이 필요합니다.`;
    return `미답변율이 ${rate.toFixed(1)}%로 높습니다. 문서 보강이 시급히 필요한 영역이 있습니다.`;
  };

  return (
    <div style={{ display: "flex", height: "100vh", overflow: "hidden", background: "var(--bg)" }}>
      <Sidebar
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        companyCode={session.companyCode}
        userName={session.name}
        theme={theme}
        onToggleTheme={toggleTheme}
        onClearChat={() => {}}
        onLogout={handleLogout}
        indexedFiles={indexedFiles}
        onIndexedUpdate={setIndexedFiles}
      />

      <main style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", background: "var(--bg)", minWidth: 0 }}>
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
            <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)" }}>관리자 대시보드</span>
            <span style={{ marginLeft: 10, fontSize: "0.75rem", color: "var(--text3)" }}>
              {session.companyCode} · {session.name}
            </span>
          </div>
        </header>

        {/* Content */}
        <div style={{ flex: 1, overflowY: "auto", padding: "24px 20px" }}>
          <div style={{ maxWidth: 900, margin: "0 auto" }}>

            {/* Error state */}
            {error && (
              <div
                className="animate-fade-in"
                style={{
                  marginBottom: 20,
                  padding: "12px 16px",
                  background: "color-mix(in srgb, var(--red) 12%, transparent)",
                  border: "1px solid color-mix(in srgb, var(--red) 30%, transparent)",
                  borderRadius: 12,
                  color: "var(--red)",
                  fontSize: "0.875rem",
                }}
              >
                데이터를 불러오는 중 오류가 발생했습니다: {error}
              </div>
            )}

            {/* ── Stat cards ── */}
            <div
              className="animate-fade-in"
              style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 16, marginBottom: 24 }}
            >
              <StatCard
                label="총 질문 수"
                value={loading ? "—" : (stats?.total_questions ?? 0).toLocaleString()}
                icon="💬"
                color="var(--accent)"
              />
              <StatCard
                label="미답변율"
                value={loading ? "—" : `${(stats?.no_result_rate ?? 0).toFixed(1)}%`}
                icon="❓"
                color={stats && stats.no_result_rate >= 15 ? "var(--red)" : stats && stats.no_result_rate >= 5 ? "var(--yellow)" : "var(--green)"}
              />
              <StatCard
                label="인덱싱된 문서 수"
                value={loading ? "—" : (stats?.total_documents ?? 0).toLocaleString()}
                icon="📄"
                color="var(--mauve)"
              />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
              {/* ── No-result TOP 5 chart ── */}
              <div
                className="card animate-fade-in"
                style={{ padding: "20px 24px", animationDelay: "0.05s" }}
              >
                <h2 style={{ fontSize: "0.875rem", fontWeight: 700, color: "var(--text)", marginBottom: 16, display: "flex", alignItems: "center", gap: 8 }}>
                  <span>미답변 질문 TOP 5</span>
                  <span style={{ fontSize: "0.7rem", fontWeight: 400, color: "var(--text3)", padding: "2px 8px", background: "var(--surface)", borderRadius: 99 }}>최근 7일</span>
                </h2>

                {loading ? (
                  <SkeletonBars />
                ) : noResultTop.length === 0 ? (
                  <div style={{ textAlign: "center", padding: "24px 0", color: "var(--text3)", fontSize: "0.8125rem" }}>
                    미답변 질문이 없습니다.
                  </div>
                ) : (
                  <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    {noResultTop.map((item, i) => (
                      <div key={i}>
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 4 }}>
                          <span
                            style={{
                              fontSize: "0.78rem",
                              color: "var(--text2)",
                              flex: 1,
                              overflow: "hidden",
                              textOverflow: "ellipsis",
                              whiteSpace: "nowrap",
                              marginRight: 8,
                            }}
                            title={item.question}
                          >
                            {item.question}
                          </span>
                          <span style={{ fontSize: "0.75rem", fontWeight: 700, color: "var(--text)", flexShrink: 0 }}>
                            {item.count}건
                          </span>
                        </div>
                        <div style={{ height: 6, background: "var(--surface)", borderRadius: 99, overflow: "hidden" }}>
                          <div
                            style={{
                              height: "100%",
                              width: `${Math.round((item.count / maxCount) * 100)}%`,
                              background: i === 0 ? "var(--red)" : i === 1 ? "var(--yellow)" : "var(--accent)",
                              borderRadius: 99,
                              transition: "width 0.6s ease",
                            }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* ── AI Analysis ── */}
              <div
                className="card animate-fade-in"
                style={{ padding: "20px 24px", animationDelay: "0.1s" }}
              >
                <h2 style={{ fontSize: "0.875rem", fontWeight: 700, color: "var(--text)", marginBottom: 16 }}>
                  AI 분석
                </h2>

                <div style={{ display: "flex", gap: 14, alignItems: "flex-start" }}>
                  <div
                    style={{
                      width: 52,
                      height: 52,
                      borderRadius: 14,
                      overflow: "hidden",
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      flexShrink: 0,
                      display: "flex",
                      alignItems: "flex-start",
                      justifyContent: "center",
                    }}
                  >
                    <Image
                      src="/buddy.png"
                      alt="Buddy"
                      width={52}
                      height={52}
                      className="buddy-img"
                      style={{ objectFit: "cover", objectPosition: "top" }}
                    />
                  </div>

                  <div
                    style={{
                      background: "var(--surface)",
                      border: "1px solid var(--border)",
                      borderRadius: "4px 14px 14px 14px",
                      padding: "12px 14px",
                      flex: 1,
                    }}
                  >
                    {loading ? (
                      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                        <SkeletonLine width="90%" />
                        <SkeletonLine width="70%" />
                        <SkeletonLine width="80%" />
                      </div>
                    ) : (
                      <p style={{ fontSize: "0.8125rem", color: "var(--text2)", lineHeight: 1.6, margin: 0 }}>
                        {analysisText()}
                        {stats && stats.total_questions > 0 && (
                          <>
                            <br /><br />
                            <span style={{ color: "var(--text3)" }}>
                              총 {stats.total_questions.toLocaleString()}건의 질문 중{" "}
                              {stats.total_documents > 0
                                ? `${stats.total_documents}개 문서가 인덱싱되어 있습니다.`
                                : "아직 인덱싱된 문서가 없습니다. 문서를 업로드해주세요."}
                            </span>
                          </>
                        )}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────

interface StatCardProps {
  label: string;
  value: string;
  icon: string;
  color: string;
}

function StatCard({ label, value, icon, color }: StatCardProps) {
  return (
    <div
      className="card"
      style={{ padding: "20px 24px" }}
    >
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12 }}>
        <span style={{ fontSize: "0.75rem", fontWeight: 600, color: "var(--text3)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
          {label}
        </span>
        <span
          style={{
            width: 32,
            height: 32,
            borderRadius: 9,
            background: `color-mix(in srgb, ${color} 15%, transparent)`,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: "1rem",
          }}
        >
          {icon}
        </span>
      </div>
      <div style={{ fontSize: "2rem", fontWeight: 800, color, lineHeight: 1 }}>
        {value}
      </div>
    </div>
  );
}

function SkeletonBars() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {[90, 70, 55, 40, 25].map((w, i) => (
        <div key={i}>
          <div style={{ height: 10, background: "var(--surface)", borderRadius: 6, marginBottom: 6, width: `${w}%` }} />
          <div style={{ height: 6, background: "var(--surface)", borderRadius: 99 }} />
        </div>
      ))}
    </div>
  );
}

function SkeletonLine({ width }: { width: string }) {
  return (
    <div style={{ height: 12, background: "var(--surface2)", borderRadius: 6, width }} />
  );
}
