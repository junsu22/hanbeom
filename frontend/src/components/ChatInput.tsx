"use client";

import { useState, useRef, useEffect } from "react";

interface Props {
  onSend: (message: string, imageData?: string) => void;
  disabled?: boolean;
}

async function compressImage(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new window.Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      const MAX = 800;
      const ratio = Math.min(MAX / img.width, MAX / img.height, 1);
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(img.width * ratio);
      canvas.height = Math.round(img.height * ratio);
      const ctx = canvas.getContext("2d");
      if (!ctx) { URL.revokeObjectURL(url); reject(new Error("canvas")); return; }
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.72));
    };
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("load")); };
    img.src = url;
  });
}

export default function ChatInput({ onSend, disabled }: Props) {
  const [input, setInput] = useState("");
  const [imageData, setImageData] = useState<string | null>(null);
  const [showMenu, setShowMenu] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const galleryInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const menuBtnRef = useRef<HTMLButtonElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 140) + "px";
  }, [input]);

  const canSend = (input.trim().length > 0 || imageData !== null) && !disabled;

  const handleSubmit = () => {
    if (!canSend || disabled) return;
    onSend(input.trim(), imageData ?? undefined);
    setInput("");
    setImageData(null);
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const compressed = await compressImage(file);
      setImageData(compressed);
    } catch { /* ignore */ }
    e.target.value = "";
  };

  return (
    <div
      style={{
        borderTop: "1px solid var(--border)",
        background: "var(--bg)",
        padding: "12px 16px 16px",
        flexShrink: 0,
      }}
    >
      <div style={{ maxWidth: 760, margin: "0 auto" }}>
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            gap: 0,
            background: "var(--input-bg)",
            border: "1.5px solid var(--border)",
            borderRadius: 16,
            overflow: "hidden",
            transition: "border-color 0.2s ease, box-shadow 0.2s ease",
          }}
          onFocusCapture={(e) => {
            if (e.target.tagName === "TEXTAREA") {
              (e.currentTarget as HTMLDivElement).style.borderColor = "var(--accent)";
              (e.currentTarget as HTMLDivElement).style.boxShadow = "0 0 0 3px var(--glow)";
            }
          }}
          onBlurCapture={(e) => {
            if (e.target.tagName === "TEXTAREA") {
              (e.currentTarget as HTMLDivElement).style.borderColor = "var(--border)";
              (e.currentTarget as HTMLDivElement).style.boxShadow = "none";
            }
          }}
        >
          {/* Image preview strip */}
          {imageData && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 8,
                padding: "10px 12px 0",
              }}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={imageData}
                alt="미리보기"
                style={{
                  height: 64,
                  width: 64,
                  objectFit: "cover",
                  borderRadius: 8,
                  border: "1px solid var(--border)",
                  flexShrink: 0,
                }}
              />
              <button
                onClick={() => setImageData(null)}
                aria-label="이미지 제거"
                style={{
                  width: 22,
                  height: 22,
                  borderRadius: "50%",
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  color: "var(--text3)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  cursor: "pointer",
                  fontSize: 12,
                  flexShrink: 0,
                }}
              >
                ×
              </button>
            </div>
          )}

          {/* Text row */}
          <div
            style={{
              display: "flex",
              gap: 8,
              alignItems: "flex-end",
              padding: "10px 10px 10px 16px",
            }}
          >
            {/* Image attach button + popup menu */}
            <div style={{ position: "relative", flexShrink: 0 }}>
              <button
                ref={menuBtnRef}
                onClick={() => !disabled && setShowMenu((v) => !v)}
                disabled={disabled}
                aria-label="이미지 첨부"
                style={{
                  width: 34,
                  height: 34,
                  borderRadius: 10,
                  background: "transparent",
                  border: "1px solid var(--border)",
                  color: imageData ? "var(--accent)" : "var(--text3)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  cursor: disabled ? "not-allowed" : "pointer",
                  transition: "color 0.15s, border-color 0.15s",
                }}
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                  <circle cx="8.5" cy="8.5" r="1.5" />
                  <polyline points="21 15 16 10 5 21" />
                </svg>
              </button>

              {/* Popup menu */}
              {showMenu && (
                <>
                  {/* backdrop */}
                  <div
                    onClick={() => setShowMenu(false)}
                    style={{ position: "fixed", inset: 0, zIndex: 99 }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      bottom: "calc(100% + 8px)",
                      left: 0,
                      zIndex: 100,
                      background: "var(--card)",
                      border: "1px solid var(--border)",
                      borderRadius: 12,
                      boxShadow: "0 4px 20px var(--shadow)",
                      overflow: "hidden",
                      minWidth: 140,
                    }}
                  >
                    <button
                      onClick={() => { setShowMenu(false); cameraInputRef.current?.click(); }}
                      style={{
                        width: "100%",
                        padding: "11px 16px",
                        background: "transparent",
                        border: "none",
                        borderBottom: "1px solid var(--border)",
                        color: "var(--text)",
                        fontSize: "0.875rem",
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        cursor: "pointer",
                        textAlign: "left",
                      }}
                    >
                      <span style={{ fontSize: 16 }}>📷</span> 사진 찍기
                    </button>
                    <button
                      onClick={() => { setShowMenu(false); galleryInputRef.current?.click(); }}
                      style={{
                        width: "100%",
                        padding: "11px 16px",
                        background: "transparent",
                        border: "none",
                        color: "var(--text)",
                        fontSize: "0.875rem",
                        display: "flex",
                        alignItems: "center",
                        gap: 10,
                        cursor: "pointer",
                        textAlign: "left",
                      }}
                    >
                      <span style={{ fontSize: 16 }}>🖼️</span> 보관함
                    </button>
                  </div>
                </>
              )}

              {/* Hidden inputs */}
              <input ref={cameraInputRef} type="file" accept="image/*" capture="environment" style={{ display: "none" }} onChange={handleFileChange} />
              <input ref={galleryInputRef} type="file" accept="image/*" style={{ display: "none" }} onChange={handleFileChange} />
            </div>

            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSubmit();
                }
              }}
              placeholder="사소한 것도 괜찮아요, 버디에게 무엇이든 물어보세요!"
              disabled={disabled}
              rows={1}
              style={{
                flex: 1,
                resize: "none",
                background: "transparent",
                border: "none",
                outline: "none",
                color: "var(--text)",
                fontSize: "0.875rem",
                lineHeight: 1.6,
                maxHeight: 140,
                minHeight: 24,
                caretColor: "var(--accent)",
              }}
            />

            {/* Send button */}
            <button
              onClick={handleSubmit}
              disabled={!canSend}
              aria-label="전송"
              style={{
                width: 36,
                height: 36,
                borderRadius: 10,
                background: canSend ? "var(--accent)" : "var(--surface)",
                border: "none",
                color: canSend ? "#fff" : "var(--text3)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: canSend ? "pointer" : "not-allowed",
                flexShrink: 0,
                transition: "background 0.15s ease, color 0.15s ease, transform 0.1s ease",
                transform: "scale(1)",
              }}
              onMouseDown={(e) => {
                if (canSend) (e.currentTarget as HTMLButtonElement).style.transform = "scale(0.92)";
              }}
              onMouseUp={(e) => {
                (e.currentTarget as HTMLButtonElement).style.transform = "scale(1)";
              }}
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <line x1="22" y1="2" x2="11" y2="13" />
                <polygon points="22 2 15 22 11 13 2 9 22 2" />
              </svg>
            </button>
          </div>
        </div>

        <p
          style={{
            fontSize: "0.7rem",
            color: "var(--text3)",
            textAlign: "center",
            marginTop: 8,
          }}
        >
          Enter로 전송 · Shift+Enter로 줄바꿈
        </p>
      </div>
    </div>
  );
}
