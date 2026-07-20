"use client";

import { useState, useRef, useEffect } from "react";

interface Props {
  onSend: (message: string) => void;
  disabled?: boolean;
}

export default function ChatInput({ onSend, disabled }: Props) {
  const [input, setInput] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 140) + "px";
  }, [input]);

  const canSend = input.trim().length > 0 && !disabled;

  const handleSubmit = () => {
    const trimmed = input.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setInput("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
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
            gap: 10,
            alignItems: "flex-end",
            background: "var(--input-bg)",
            border: "1.5px solid var(--border)",
            borderRadius: 16,
            padding: "10px 10px 10px 16px",
            transition: "border-color 0.2s ease, box-shadow 0.2s ease",
          }}
          // Highlight border on textarea focus via JS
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
