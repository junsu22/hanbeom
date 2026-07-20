---
name: WithBuddy v2 project structure
description: Next.js 16 App Router file layout, routing conventions, API shape, auth pattern
type: project
---

# App Router layout

- `src/app/layout.tsx` — root layout, injects inline theme-init script to avoid flash
- `src/app/page.tsx` — login page (/)
- `src/app/chat/page.tsx` — chat page (/chat), auth-guards via sessionStorage
- `src/app/globals.css` — Catppuccin CSS variables + animation/utility classes

# Components (`src/components/`)

- `Sidebar.tsx` — accepts open/onClose, companyCode, userName, theme, onToggleTheme, onClearChat, onLogout, indexedFiles, onIndexedUpdate
- `ChatMessage.tsx` — accepts message: Message, isLatest?: boolean
- `ChatInput.tsx` — accepts onSend, disabled
- `WelcomeScreen.tsx` — accepts userName, onQuickQuestion

# Types (`src/types/chat.ts`)

ConversationTurn, ChatRequest, Source, ChatResponse, Message, IngestResult — do not modify

# API (`src/lib/api.ts`)

- chatStream(question, companyCode, history) — async generator, SSE
- chatSync(question, companyCode, history) — fallback fetch
- ingestFiles(files, companyCode) — multipart POST
- healthCheck() — GET /health

# Auth pattern

- No backend auth; sessionStorage key `wb_session` holds `{ companyCode, name }`
- Theme stored in sessionStorage key `wb_theme`; initialized via inline script in layout to avoid flash
- /chat redirects to / if session missing

# Next.js version notes (16.2.10)

- useRouter from `next/navigation` (not next/router)
- App Router only; no pages/ directory
- `params` is a Promise in dynamic segments (await params)
- Image: width+height required unless fill=true or static import
