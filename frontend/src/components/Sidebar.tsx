"use client";

import Image from "next/image";
import Link from "next/link";
import { useState, useRef } from "react";
import { usePathname } from "next/navigation";
import { ingestFiles } from "@/lib/api";
import type { IngestResult } from "@/types/chat";

interface Props {
  open: boolean;
  onClose: () => void;
  companyCode: string;
  userName: string;
  theme: "dark" | "light";
  onToggleTheme: () => void;
  onClearChat: () => void;
  onLogout: () => void;
  indexedFiles: Record<string, boolean>;
  onIndexedUpdate: (files: Record<string, boolean>) => void;
}

type Tab = "file";

const NAV_ITEMS = [
  {
    href: "/chat",
    label: "채팅",
    icon: (
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
      </svg>
    ),
  },
  {
    href: "/admin",
    label: "대시보드",
    icon: (
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <rect x="3" y="3" width="7" height="7" />
        <rect x="14" y="3" width="7" height="7" />
        <rect x="14" y="14" width="7" height="7" />
        <rect x="3" y="14" width="7" height="7" />
      </svg>
    ),
  },
  {
    href: "/admin/documents",
    label: "문서 관리",
    icon: (
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <polyline points="14 2 14 8 20 8" />
        <line x1="9" y1="13" x2="15" y2="13" />
        <line x1="9" y1="17" x2="13" y2="17" />
      </svg>
    ),
  },
];

export default function Sidebar({
  open,
  onClose,
  companyCode,
  userName,
  theme,
  onToggleTheme,
  onClearChat,
  onLogout,
  indexedFiles,
  onIndexedUpdate,
}: Props) {
  const pathname = usePathname();
  const [tab, setTab] = useState<Tab>("file");
  const [files, setFiles] = useState<File[]>([]);
  const [ingesting, setIngesting] = useState(false);
  const [result, setResult] = useState<IngestResult | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleIngest = async () => {
    if (!files.length) return;
    setIngesting(true);
    setResult(null);
    try {
      const res = await ingestFiles(files, companyCode);
      setResult(res);
      if (!res.error) {
        const updated = { ...indexedFiles };
        files.forEach((f) => (updated[f.name] = true));
        onIndexedUpdate(updated);
        setFiles([]);
      }
    } catch (e) {
      setResult({ indexed: 0, skipped: 0, error: String(e) });
    }
    setIngesting(false);
  };

  const addFiles = (incoming: File[]) => {
    setFiles((prev) => {
      const names = new Set(prev.map((f) => f.name));
      return [...prev, ...incoming.filter((f) => !names.has(f.name))];
    });
    setResult(null);
  };

  // Determine active nav item: exact match for /admin, prefix match otherwise
  const isNavActive = (href: string) => {
    if (href === "/admin") return pathname === "/admin";
    return pathname === href || pathname.startsWith(href + "/");
  };

  if (!open) return null;

  return (
    <>
      {/* Backdrop on mobile */}
      <div
        aria-hidden
        onClick={onClose}
        style={{
          position: "fixed",
          inset: 0,
          background: "rgba(0,0,0,0.45)",
          zIndex: 40,
          display: "none",
        }}
        className="sidebar-backdrop"
      />

      <aside
        style={{
          width: 280,
          flexShrink: 0,
          height: "100vh",
          display: "flex",
          flexDirection: "column",
          background: "var(--bg2)",
          borderRight: "1px solid var(--border)",
          overflowY: "auto",
          overflowX: "hidden",
          zIndex: 50,
        }}
      >
        {/* ── Header ── */}
        <div
          style={{
            padding: "16px 16px 12px",
            display: "flex",
            alignItems: "center",
            gap: 10,
            borderBottom: "1px solid var(--border)",
          }}
        >
          <div
            style={{
              width: 34,
              height: 34,
              borderRadius: 10,
              overflow: "hidden",
              flexShrink: 0,
              border: "1px solid var(--border)",
            }}
          >
            <Image
              src="/buddy.png"
              alt="Buddy"
              width={34}
              height={47}
              className="buddy-img"
              style={{ width: 34, height: 47, objectFit: "cover", objectPosition: "top" }}
            />
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: "0.9rem", fontWeight: 700, color: "var(--text)", lineHeight: 1.2 }}>
              WithBuddy 2.0
            </div>
            <div style={{ fontSize: "0.7rem", color: "var(--text3)", marginTop: 1 }}>
              {companyCode}
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="사이드바 닫기"
            style={{
              width: 28,
              height: 28,
              borderRadius: 8,
              background: "transparent",
              border: "none",
              color: "var(--text3)",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              flexShrink: 0,
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>

        {/* ── User info ── */}
        <div
          style={{
            margin: "12px 12px 0",
            padding: "10px 12px",
            background: "var(--surface)",
            borderRadius: 12,
            border: "1px solid var(--border)",
            display: "flex",
            alignItems: "center",
            gap: 10,
          }}
        >
          <div
            style={{
              width: 32,
              height: 32,
              borderRadius: 10,
              background: "var(--accent)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              color: "#fff",
              fontWeight: 700,
              fontSize: "0.875rem",
              flexShrink: 0,
            }}
          >
            {userName.charAt(0)}
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: "0.8125rem", fontWeight: 600, color: "var(--text)", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
              {userName}
            </div>
            <div style={{ fontSize: "0.7rem", color: "var(--text3)" }}>{companyCode}</div>
          </div>
        </div>

        {/* ── Navigation ── */}
        <div style={{ padding: "12px 12px 0" }}>
          <div
            style={{
              fontSize: "0.65rem",
              fontWeight: 700,
              letterSpacing: "0.08em",
              textTransform: "uppercase",
              color: "var(--text3)",
              marginBottom: 6,
              paddingLeft: 4,
            }}
          >
            메뉴
          </div>
          <nav style={{ display: "flex", flexDirection: "column", gap: 2 }}>
            {NAV_ITEMS.map((item) => {
              const active = isNavActive(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 9,
                    padding: "8px 10px",
                    borderRadius: 10,
                    fontSize: "0.8125rem",
                    fontWeight: active ? 600 : 400,
                    color: active ? "var(--accent)" : "var(--text2)",
                    background: active
                      ? "color-mix(in srgb, var(--accent) 12%, transparent)"
                      : "transparent",
                    border: active
                      ? "1px solid color-mix(in srgb, var(--accent) 25%, transparent)"
                      : "1px solid transparent",
                    textDecoration: "none",
                    transition: "background 0.15s, color 0.15s, border-color 0.15s",
                  }}
                  onMouseEnter={(e) => {
                    if (!active) {
                      (e.currentTarget as HTMLAnchorElement).style.background = "var(--surface)";
                      (e.currentTarget as HTMLAnchorElement).style.color = "var(--text)";
                    }
                  }}
                  onMouseLeave={(e) => {
                    if (!active) {
                      (e.currentTarget as HTMLAnchorElement).style.background = "transparent";
                      (e.currentTarget as HTMLAnchorElement).style.color = "var(--text2)";
                    }
                  }}
                >
                  <span style={{ color: active ? "var(--accent)" : "var(--text3)", flexShrink: 0 }}>
                    {item.icon}
                  </span>
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        {/* ── Theme toggle ── */}
        <div style={{ padding: "12px 12px 0" }}>
          <button
            onClick={onToggleTheme}
            style={{
              width: "100%",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              padding: "9px 12px",
              background: "var(--surface)",
              border: "1px solid var(--border)",
              borderRadius: 12,
              cursor: "pointer",
              color: "var(--text2)",
              fontSize: "0.8125rem",
              transition: "background 0.15s",
            }}
          >
            <span>{theme === "dark" ? "🌙 다크 모드" : "☀️ 라이트 모드"}</span>
            {/* Toggle pill */}
            <div
              style={{
                width: 36,
                height: 20,
                borderRadius: 99,
                background: theme === "dark" ? "var(--accent)" : "var(--border)",
                position: "relative",
                flexShrink: 0,
                transition: "background 0.2s",
              }}
            >
              <div
                style={{
                  position: "absolute",
                  top: 2,
                  left: theme === "dark" ? 18 : 2,
                  width: 16,
                  height: 16,
                  borderRadius: "50%",
                  background: "#fff",
                  transition: "left 0.2s",
                  boxShadow: "0 1px 4px rgba(0,0,0,0.3)",
                }}
              />
            </div>
          </button>
        </div>

        {/* ── Divider ── */}
        <Divider />

        {/* ── Document indexing ── */}
        <section style={{ padding: "0 12px" }}>
          <SectionLabel>문서 업로드</SectionLabel>

          {tab === "file" && (
            <div>
              <label
                onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  addFiles(Array.from(e.dataTransfer.files));
                }}
                style={{
                  display: "block",
                  border: `2px dashed ${dragging ? "var(--accent)" : "var(--border)"}`,
                  borderRadius: 12,
                  padding: "20px 16px",
                  textAlign: "center",
                  cursor: "pointer",
                  background: dragging ? "var(--glow)" : "transparent",
                  transition: "border-color 0.15s, background 0.15s",
                }}
              >
                <div style={{ fontSize: "1.25rem", marginBottom: 6 }}>📄</div>
                <div style={{ fontSize: "0.75rem", color: "var(--text2)", lineHeight: 1.4 }}>
                  파일을 드래그하거나<br />
                  <span style={{ color: "var(--accent)", fontWeight: 600 }}>클릭해서 선택</span>하세요
                </div>
                <div style={{ fontSize: "0.65rem", color: "var(--text3)", marginTop: 4 }}>
                  PDF · DOCX · TXT · MD
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  multiple
                  accept=".txt,.md,.pdf,.docx,.doc"
                  style={{ display: "none" }}
                  onChange={(e) => addFiles(Array.from(e.target.files || []))}
                />
              </label>

              {files.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    {files.map((f) => (
                      <div
                        key={f.name}
                        style={{
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "space-between",
                          padding: "6px 10px",
                          background: "var(--surface)",
                          borderRadius: 8,
                          border: "1px solid var(--border)",
                        }}
                      >
                        <span style={{ fontSize: "0.75rem", color: "var(--text2)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>
                          {f.name}
                        </span>
                        <div style={{ display: "flex", alignItems: "center", gap: 6, flexShrink: 0 }}>
                          <span
                            style={{
                              fontSize: "0.65rem",
                              padding: "2px 7px",
                              borderRadius: 99,
                              background: indexedFiles[f.name]
                                ? "color-mix(in srgb, var(--green) 15%, transparent)"
                                : "color-mix(in srgb, var(--yellow) 15%, transparent)",
                              color: indexedFiles[f.name] ? "var(--green)" : "var(--yellow)",
                            }}
                          >
                            {indexedFiles[f.name] ? "완료" : "대기"}
                          </span>
                          <button
                            onClick={() => setFiles((prev) => prev.filter((x) => x.name !== f.name))}
                            style={{
                              background: "none",
                              border: "none",
                              color: "var(--text3)",
                              cursor: "pointer",
                              fontSize: "0.75rem",
                              lineHeight: 1,
                              padding: 2,
                            }}
                            aria-label={`${f.name} 제거`}
                          >
                            ✕
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                  <button
                    onClick={handleIngest}
                    disabled={ingesting}
                    className="btn-primary"
                    style={{ width: "100%", marginTop: 8, padding: "9px" }}
                  >
                    {ingesting ? "인덱싱 중..." : "인덱싱 시작"}
                  </button>
                </div>
              )}
            </div>
          )}

          {/* Ingest result */}
          {result && (
            <div
              style={{
                marginTop: 8,
                padding: "9px 12px",
                borderRadius: 10,
                fontSize: "0.75rem",
                background: result.error
                  ? "color-mix(in srgb, var(--red) 12%, transparent)"
                  : "color-mix(in srgb, var(--green) 12%, transparent)",
                border: `1px solid ${result.error
                  ? "color-mix(in srgb, var(--red) 25%, transparent)"
                  : "color-mix(in srgb, var(--green) 25%, transparent)"}`,
                color: result.error ? "var(--red)" : "var(--green)",
              }}
            >
              {result.error
                ? `오류: ${result.error}`
                : `${result.indexed}청크 인덱싱 완료 · ${result.skipped}건 스킵`}
            </div>
          )}
        </section>

        {/* ── Indexed files list ── */}
        {Object.keys(indexedFiles).length > 0 && (
          <>
            <Divider />
            <section style={{ padding: "0 12px" }}>
              <SectionLabel>인덱싱 완료 ({Object.keys(indexedFiles).length})</SectionLabel>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                {Object.keys(indexedFiles).map((name) => (
                  <div
                    key={name}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      padding: "5px 8px",
                      borderRadius: 8,
                    }}
                  >
                    <span style={{ fontSize: "0.75rem", color: "var(--text2)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>
                      📄 {name}
                    </span>
                    <button
                      onClick={() => {
                        const updated = { ...indexedFiles };
                        delete updated[name];
                        onIndexedUpdate(updated);
                      }}
                      style={{
                        background: "none",
                        border: "none",
                        color: "var(--text3)",
                        cursor: "pointer",
                        fontSize: "0.75rem",
                        flexShrink: 0,
                        padding: "2px 4px",
                      }}
                      aria-label={`${name} 제거`}
                    >
                      ✕
                    </button>
                  </div>
                ))}
              </div>
            </section>
          </>
        )}

        {/* ── Footer actions ── */}
        <div style={{ marginTop: "auto", padding: "12px 12px 16px" }}>
          <div style={{ height: 1, background: "var(--border)", marginBottom: 12 }} />
          <button
            onClick={onClearChat}
            style={{
              width: "100%",
              padding: "9px 12px",
              borderRadius: 10,
              background: "var(--surface)",
              border: "1px solid var(--border)",
              color: "var(--text2)",
              fontSize: "0.8125rem",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              gap: 8,
              marginBottom: 6,
              transition: "background 0.15s",
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="3 6 5 6 21 6" />
              <path d="M19 6l-1 14H6L5 6" />
              <path d="M10 11v6M14 11v6" />
              <path d="M9 6V4h6v2" />
            </svg>
            대화 초기화
          </button>
          <button
            onClick={onLogout}
            style={{
              width: "100%",
              padding: "9px 12px",
              borderRadius: 10,
              background: "transparent",
              border: "1px solid var(--border)",
              color: "var(--text3)",
              fontSize: "0.8125rem",
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              gap: 8,
              transition: "background 0.15s, color 0.15s",
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
              <polyline points="16 17 21 12 16 7" />
              <line x1="21" y1="12" x2="9" y2="12" />
            </svg>
            로그아웃
          </button>
          <p style={{ fontSize: "0.65rem", color: "var(--text3)", textAlign: "center", marginTop: 12 }}>
            WithBuddy 2.0 · RAG · Multi-Agent
          </p>
        </div>
      </aside>
    </>
  );
}

function Divider() {
  return (
    <div style={{ height: 1, background: "var(--border)", margin: "12px 0" }} />
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <div
      style={{
        fontSize: "0.65rem",
        fontWeight: 700,
        letterSpacing: "0.08em",
        textTransform: "uppercase",
        color: "var(--text3)",
        marginBottom: 8,
      }}
    >
      {children}
    </div>
  );
}
