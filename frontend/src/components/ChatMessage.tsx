"use client";

import Image from "next/image";
import { useState } from "react";
import type { Message } from "@/types/chat";

interface Props {
  message: Message;
  isLatest?: boolean;
}

export default function ChatMessage({ message, isLatest }: Props) {
  const [showSources, setShowSources] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const isBot = message.role === "assistant";

  return (
    <>
      <div
        className="animate-fade-in"
        style={{
          display: "flex",
          flexDirection: isBot ? "row" : "row-reverse",
          gap: 10,
          padding: "4px 0",
          alignItems: "flex-start",
          animationDelay: isLatest ? "0s" : "0s",
        }}
      >
        {/* Avatar */}
        <div style={{ flexShrink: 0, marginTop: 2 }}>
          {isBot ? (
            <div
              style={{
                width: 36,
                height: 36,
                borderRadius: 10,
                overflow: "hidden",
                border: "1px solid var(--border)",
                background: "var(--surface)",
              }}
            >
              <Image
                src="/buddy2.png"
                alt="Buddy"
                width={36}
                height={36}
                style={{
                  width: 36,
                  height: 36,
                  objectFit: "none",
                  objectPosition: "50% 18%",
                }}
              />
            </div>
          ) : (
            <div
              style={{
                width: 36,
                height: 36,
                borderRadius: 10,
                background: "var(--accent)",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                color: "#fff",
                fontSize: "0.8125rem",
                fontWeight: 700,
                flexShrink: 0,
              }}
            >
              나
            </div>
          )}
        </div>

        {/* Bubble + sources */}
        <div style={{ maxWidth: "76%", minWidth: 0 }}>
          {/* Role label */}
          <div
            style={{
              fontSize: "0.7rem",
              fontWeight: 600,
              color: "var(--text3)",
              marginBottom: 4,
              textAlign: isBot ? "left" : "right",
              letterSpacing: "0.02em",
            }}
          >
            {isBot ? "Buddy" : "나"}
          </div>

          {/* Message bubble */}
          <div
            className="prose-message"
            style={{
              display: "inline-block",
              padding: "12px 16px",
              borderRadius: isBot ? "4px 16px 16px 16px" : "16px 4px 16px 16px",
              background: isBot ? "var(--card)" : "var(--accent)",
              border: isBot ? "1px solid var(--border)" : "none",
              color: isBot ? "var(--text)" : "#fff",
              boxShadow: "0 2px 8px var(--shadow)",
              lineHeight: 1.65,
              fontSize: "0.875rem",
              whiteSpace: "pre-wrap",
              wordBreak: "break-word",
            }}
          >
            {/* 첨부 이미지 (유저 메시지) */}
            {!isBot && message.imageData && (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={message.imageData}
                alt="첨부 이미지"
                onClick={() => setModalOpen(true)}
                style={{
                  display: "block",
                  maxWidth: "100%",
                  maxHeight: 200,
                  borderRadius: 8,
                  cursor: "pointer",
                  marginBottom: message.content ? 8 : 0,
                  objectFit: "cover",
                }}
              />
            )}

            {/* 텍스트 내용 */}
            {message.content ? (
              message.content.replace(/\n{2,}/g, "\n")
            ) : isBot ? (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 8, opacity: 0.6 }}>
                <span style={{ display: "flex", gap: 3 }}>
                  <span className="bounce-dot" style={{ width: 5, height: 5 }} />
                  <span className="bounce-dot" style={{ width: 5, height: 5 }} />
                  <span className="bounce-dot" style={{ width: 5, height: 5 }} />
                </span>
                <span style={{ fontSize: "0.8rem" }}>생각 중...</span>
              </span>
            ) : null}
          </div>

          {/* Sources */}
          {isBot && message.sources && message.sources.length > 0 && (
            <div style={{ marginTop: 8 }}>
              <button
                onClick={() => setShowSources((v) => !v)}
                style={{
                  background: "none",
                  border: "none",
                  padding: "4px 0",
                  fontSize: "0.75rem",
                  color: showSources ? "var(--accent)" : "var(--text3)",
                  cursor: "pointer",
                  display: "flex",
                  alignItems: "center",
                  gap: 5,
                  transition: "color 0.15s",
                }}
              >
                <svg
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  style={{
                    transform: showSources ? "rotate(90deg)" : "rotate(0deg)",
                    transition: "transform 0.2s",
                  }}
                >
                  <polyline points="9 18 15 12 9 6" />
                </svg>
                출처 {message.sources.length}건 {showSources ? "접기" : "보기"}
              </button>

              {showSources && (
                <div
                  className="animate-fade-in"
                  style={{ display: "flex", flexDirection: "column", gap: 6, marginTop: 6 }}
                >
                  {message.sources.map((src, i) => (
                    <div
                      key={i}
                      style={{
                        background: "var(--surface)",
                        border: "1px solid var(--border)",
                        borderRadius: 10,
                        padding: "10px 12px",
                        borderLeft: "3px solid var(--accent)",
                      }}
                    >
                      <div
                        style={{
                          fontSize: "0.75rem",
                          fontWeight: 600,
                          color: "var(--accent)",
                          marginBottom: 4,
                          display: "flex",
                          alignItems: "center",
                          gap: 5,
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                          <polyline points="14 2 14 8 20 8" />
                        </svg>
                        {src.source}
                      </div>
                      <p
                        style={{
                          fontSize: "0.75rem",
                          color: "var(--text2)",
                          lineHeight: 1.5,
                          margin: 0,
                          display: "-webkit-box",
                          WebkitLineClamp: 3,
                          WebkitBoxOrient: "vertical",
                          overflow: "hidden",
                        }}
                      >
                        {src.content}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* 이미지 확대 모달 */}
      {modalOpen && message.imageData && (
        <div
          onClick={() => setModalOpen(false)}
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,0.88)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 1000,
            padding: 20,
          }}
        >
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={message.imageData}
            alt="이미지 원본"
            onClick={(e) => e.stopPropagation()}
            style={{
              maxWidth: "90vw",
              maxHeight: "90vh",
              borderRadius: 12,
              objectFit: "contain",
              boxShadow: "0 8px 40px rgba(0,0,0,0.6)",
            }}
          />
          <button
            onClick={() => setModalOpen(false)}
            aria-label="닫기"
            style={{
              position: "absolute",
              top: 16,
              right: 16,
              width: 36,
              height: 36,
              borderRadius: "50%",
              background: "rgba(255,255,255,0.15)",
              border: "1px solid rgba(255,255,255,0.3)",
              color: "#fff",
              fontSize: 18,
              cursor: "pointer",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            ×
          </button>
        </div>
      )}
    </>
  );
}
