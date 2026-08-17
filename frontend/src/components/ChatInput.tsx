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
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const galleryInputRef = useRef<HTMLInputElement>(null);
  const cameraInputRef = useRef<HTMLInputElement>(null);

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
            {/* Gallery button */}
            <button
              onClick={() => galleryInputRef.current?.click()}
              disabled={disabled}
              aria-label="갤러리에서 선택"
              title="갤러리에서 선택"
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
                flexShrink: 0,
                transition: "color 0.15s, border-color 0.15s",
              }}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                <circle cx="8.5" cy="8.5" r="1.5" />
                <polyline points="21 15 16 10 5 21" />
              </svg>
            </button>
            {/* Gallery input — no capture, iOS shows Photo Library + Browse */}
            <input
              ref={galleryInputRef}
              type="file"
              accept="image/*"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />
            {/* Camera button */}
            <button
              onClick={() => cameraInputRef.current?.click()}
              disabled={disabled}
              aria-label="카메라로 촬영"
              title="카메라로 촬영"
              style={{
                width: 34,
                height: 34,
                borderRadius: 10,
                background: "transparent",
                border: "1px solid var(--border)",
                color: "var(--text3)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                cursor: disabled ? "not-allowed" : "pointer",
                flexShrink: 0,
                transition: "color 0.15s, border-color 0.15s",
              }}
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z" />
                <circle cx="12" cy="13" r="4" />
              </svg>
            </button>
            {/* Camera input — capture="environment" forces camera */}
            <input
              ref={cameraInputRef}
              type="file"
              accept="image/*"
              capture="environment"
              style={{ display: "none" }}
              onChange={handleFileChange}
            />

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
