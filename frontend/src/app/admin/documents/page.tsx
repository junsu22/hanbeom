"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import Sidebar from "@/components/Sidebar";
import { getDocuments, deleteDocument, ingestFiles } from "@/lib/api";
import type { DocumentItem } from "@/lib/api";

interface Session {
  companyCode: string;
  name: string;
}

export default function DocumentsPage() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [indexedFiles, setIndexedFiles] = useState<Record<string, boolean>>({});
  const [deletingSource, setDeletingSource] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<{ indexed: number; skipped: number; error?: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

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

  const fetchDocuments = useCallback(async (companyCode: string) => {
    setLoading(true);
    setError(null);
    try {
      const docs = await getDocuments(companyCode);
      setDocuments(docs);
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!session) return;
    fetchDocuments(session.companyCode);
  }, [session, fetchDocuments]);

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

  const handleDelete = useCallback(async (source: string) => {
    if (!session) return;
    if (!window.confirm(`"${source}" 문서를 삭제하시겠습니까?`)) return;
    setDeletingSource(source);
    try {
      await deleteDocument(session.companyCode, source);
      setDocuments((prev) => prev.filter((d) => d.source !== source));
    } catch (e) {
      alert(`삭제 실패: ${String(e)}`);
    } finally {
      setDeletingSource(null);
    }
  }, [session]);

  const handleUpload = useCallback(async (files: File[]) => {
    if (!session || files.length === 0) return;
    setUploading(true);
    setUploadResult(null);
    try {
      const result = await ingestFiles(files, session.companyCode);
      setUploadResult(result);
      if (!result.error) {
        await fetchDocuments(session.companyCode);
      }
    } catch (e) {
      setUploadResult({ indexed: 0, skipped: 0, error: String(e) });
    } finally {
      setUploading(false);
    }
  }, [session, fetchDocuments]);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const files = Array.from(e.dataTransfer.files);
    if (files.length) handleUpload(files);
  }, [handleUpload]);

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

  const filtered = documents.filter((d) =>
    d.source.toLowerCase().includes(search.toLowerCase())
  );

  function formatDate(iso: string) {
    try {
      return new Date(iso).toLocaleDateString("ko-KR", {
        year: "numeric", month: "2-digit", day: "2-digit",
      });
    } catch {
      return iso;
    }
  }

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
                width: 36, height: 36, borderRadius: 10,
                background: "var(--surface)", border: "1px solid var(--border)",
                color: "var(--text2)", display: "flex", alignItems: "center",
                justifyContent: "center", cursor: "pointer", flexShrink: 0,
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
            <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--text)" }}>문서 관리</span>
            <span style={{ marginLeft: 10, fontSize: "0.75rem", color: "var(--text3)" }}>
              {session.companyCode} · {session.name}
            </span>
          </div>
          <button
            onClick={() => fetchDocuments(session.companyCode)}
            disabled={loading}
            style={{
              padding: "7px 14px", borderRadius: 10,
              background: "var(--surface)", border: "1px solid var(--border)",
              color: "var(--text2)", fontSize: "0.8rem", cursor: "pointer",
            }}
          >
            새로고침
          </button>
        </header>

        {/* Content */}
        <div style={{ flex: 1, overflowY: "auto", padding: "24px 20px" }}>
          <div style={{ maxWidth: 900, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 }}>

            {/* ── Upload area ── */}
            <div
              className="animate-fade-in"
              onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              role="button"
              tabIndex={0}
              aria-label="파일 업로드 영역"
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click(); }}
              style={{
                border: `2px dashed ${dragging ? "var(--accent)" : "var(--border)"}`,
                borderRadius: 16,
                padding: "32px 24px",
                textAlign: "center",
                cursor: uploading ? "not-allowed" : "pointer",
                background: dragging ? "color-mix(in srgb, var(--accent) 6%, transparent)" : "var(--card)",
                transition: "border-color 0.15s, background 0.15s",
                boxShadow: "0 2px 12px var(--shadow)",
              }}
            >
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".txt,.md,.pdf,.docx,.doc"
                style={{ display: "none" }}
                onChange={(e) => {
                  const files = Array.from(e.target.files || []);
                  if (files.length) handleUpload(files);
                  e.target.value = "";
                }}
                disabled={uploading}
              />
              <div style={{ fontSize: "2rem", marginBottom: 8 }}>
                {uploading ? "⏳" : "📂"}
              </div>
              <p style={{ fontSize: "0.9375rem", fontWeight: 600, color: "var(--text)", marginBottom: 4 }}>
                {uploading ? "업로드 중..." : "파일을 드래그하거나 클릭해서 선택"}
              </p>
              <p style={{ fontSize: "0.8rem", color: "var(--text3)" }}>
                PDF · DOCX · TXT · MD 지원
              </p>
            </div>

            {/* Upload result */}
            {uploadResult && (
              <div
                className="animate-fade-in"
                style={{
                  padding: "12px 16px",
                  borderRadius: 12,
                  fontSize: "0.8125rem",
                  background: uploadResult.error
                    ? "color-mix(in srgb, var(--red) 12%, transparent)"
                    : "color-mix(in srgb, var(--green) 12%, transparent)",
                  border: `1px solid ${uploadResult.error
                    ? "color-mix(in srgb, var(--red) 25%, transparent)"
                    : "color-mix(in srgb, var(--green) 25%, transparent)"}`,
                  color: uploadResult.error ? "var(--red)" : "var(--green)",
                }}
              >
                {uploadResult.error
                  ? `업로드 오류: ${uploadResult.error}`
                  : `${uploadResult.indexed}청크 인덱싱 완료 · ${uploadResult.skipped}건 스킵`}
              </div>
            )}

            {/* ── Error state ── */}
            {error && (
              <div
                style={{
                  padding: "12px 16px",
                  borderRadius: 12,
                  background: "color-mix(in srgb, var(--red) 12%, transparent)",
                  border: "1px solid color-mix(in srgb, var(--red) 30%, transparent)",
                  color: "var(--red)",
                  fontSize: "0.875rem",
                }}
              >
                문서 목록을 불러오지 못했습니다: {error}
              </div>
            )}

            {/* ── Document table ── */}
            <div className="card animate-fade-in" style={{ animationDelay: "0.05s", overflow: "hidden" }}>
              {/* Table header row with search */}
              <div
                style={{
                  padding: "16px 20px",
                  borderBottom: "1px solid var(--border)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "space-between",
                  gap: 12,
                }}
              >
                <h2 style={{ fontSize: "0.875rem", fontWeight: 700, color: "var(--text)", margin: 0 }}>
                  문서 목록
                  {!loading && (
                    <span style={{ marginLeft: 8, fontSize: "0.75rem", color: "var(--text3)", fontWeight: 400 }}>
                      {filtered.length}개
                    </span>
                  )}
                </h2>
                <input
                  type="search"
                  placeholder="문서명 검색..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="input-base"
                  style={{ maxWidth: 220 }}
                />
              </div>

              {/* Table */}
              {loading ? (
                <div style={{ padding: "32px 20px", display: "flex", flexDirection: "column", gap: 12 }}>
                  {[1, 2, 3].map((i) => (
                    <div key={i} style={{ height: 44, background: "var(--surface)", borderRadius: 8 }} />
                  ))}
                </div>
              ) : filtered.length === 0 ? (
                <div style={{ padding: "48px 24px", textAlign: "center", color: "var(--text3)", fontSize: "0.875rem" }}>
                  {search ? "검색 결과가 없습니다." : "아직 인덱싱된 문서가 없습니다. 위에서 파일을 업로드해주세요."}
                </div>
              ) : (
                <table style={{ width: "100%", borderCollapse: "collapse" }}>
                  <thead>
                    <tr style={{ borderBottom: "1px solid var(--border)" }}>
                      {["문서명", "청크 수", "인덱싱 날짜", ""].map((col, i) => (
                        <th
                          key={i}
                          style={{
                            padding: "10px 20px",
                            textAlign: i === 0 ? "left" : i === 3 ? "right" : "center",
                            fontSize: "0.7rem",
                            fontWeight: 700,
                            color: "var(--text3)",
                            textTransform: "uppercase",
                            letterSpacing: "0.06em",
                            whiteSpace: "nowrap",
                          }}
                        >
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {filtered.map((doc, i) => (
                      <tr
                        key={doc.source}
                        style={{
                          borderBottom: i < filtered.length - 1 ? "1px solid var(--border)" : "none",
                          transition: "background 0.1s",
                        }}
                        onMouseEnter={(e) => { (e.currentTarget as HTMLTableRowElement).style.background = "var(--surface)"; }}
                        onMouseLeave={(e) => { (e.currentTarget as HTMLTableRowElement).style.background = "transparent"; }}
                      >
                        <td style={{ padding: "12px 20px", fontSize: "0.8125rem", color: "var(--text)", maxWidth: 320 }}>
                          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                            <span style={{ flexShrink: 0, fontSize: "0.9rem" }}>📄</span>
                            <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                              {doc.source}
                            </span>
                          </div>
                        </td>
                        <td style={{ padding: "12px 20px", fontSize: "0.8125rem", color: "var(--text2)", textAlign: "center" }}>
                          {doc.chunk_count.toLocaleString()}
                        </td>
                        <td style={{ padding: "12px 20px", fontSize: "0.8125rem", color: "var(--text3)", textAlign: "center", whiteSpace: "nowrap" }}>
                          {formatDate(doc.indexed_at)}
                        </td>
                        <td style={{ padding: "12px 20px", textAlign: "right" }}>
                          <button
                            onClick={() => handleDelete(doc.source)}
                            disabled={deletingSource === doc.source}
                            aria-label={`${doc.source} 삭제`}
                            style={{
                              padding: "5px 12px",
                              borderRadius: 8,
                              background: "color-mix(in srgb, var(--red) 12%, transparent)",
                              border: "1px solid color-mix(in srgb, var(--red) 25%, transparent)",
                              color: "var(--red)",
                              fontSize: "0.75rem",
                              cursor: deletingSource === doc.source ? "not-allowed" : "pointer",
                              opacity: deletingSource === doc.source ? 0.5 : 1,
                              transition: "opacity 0.15s",
                            }}
                          >
                            {deletingSource === doc.source ? "삭제 중..." : "삭제"}
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
