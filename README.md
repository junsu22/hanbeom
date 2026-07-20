<div align="center">

# 🤝 WithBuddy 2.0

### 범용 AI 지식 어시스턴트 — RAG + Multi-Agent + SSE Streaming

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-asyncio-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=next.js&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-8B5CF6?style=for-the-badge)
![Claude](https://img.shields.io/badge/Claude-Haiku-F59E0B?style=for-the-badge)

**조직의 내부 문서를 업로드하면, AI가 문서 기반으로 정확한 답변을 실시간 스트리밍으로 제공합니다.**

</div>

---

## 📸 Screenshots

| 로그인 | 채팅 |
|--------|------|
| ![Login](images/login.png) | ![Chat](images/chat.png) |

---

## 🗺 Architecture

```
사용자 질문 (Next.js)
     │
     ▼
┌─────────────────────────────┐
│  FastAPI + Bearer 인증       │
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│  Intent 분류 (LangGraph)     │  StateGraph — 1회 LLM 호출
│  rag / chitchat / sensitive  │  Intent + Clarifying 동시 판별
└────────────┬────────────────┘
             │ rag 경로
             ▼
┌─────────────────────────────┐
│  하이브리드 검색              │  BM25 + 벡터 병렬 실행
│  kiwipiepy 형태소 분석        │  복합 질문 자동 분리
│  RRF 점수 병합               │  멀티테넌트 격리 (company_code)
└────────────┬────────────────┘
             │
             ▼
┌─────────────────────────────┐
│  Self-Verifier               │  문서 관련성 2회 판정 (오탐 방지)
│  답변 생성 (SSE Streaming)    │  Prompt Caching 적용
│  LLM Judge                   │  답변-문서 대조 4항목 검증
└────────────┬────────────────┘
             │
             ▼
     SSE 스트리밍 응답 → Next.js
```

---

## ✨ Key Features

### 🔍 Hybrid RAG Search
- BM25 키워드 + 벡터 의미 검색 **병렬 실행** 후 RRF 점수 병합
- `kiwipiepy` 한국어 형태소 분석으로 BM25 색인 품질 개선
- 복합 질문 자동 분리 → 서브쿼리별 병렬 검색 → dedup 병합
- 멀티턴 컨텍스트 rewrite

### 🤖 Multi-Agent Orchestration
- **LangGraph StateGraph** 기반 Intent 분류
- 1회 LLM 호출로 Intent + Clarifying 동시 판별 (비용 최적화)
- Intent: `rag` / `chitchat` / `out_of_scope` / `sensitive` / `clarifying`

### 🛡 Quality Assurance
- **Self-Verifier**: 검색 문서 관련성 LLM 판정 — 2회 연속 NO일 때만 차단 (오탐 방지)
- **LLM Judge**: 답변이 문서 내용을 정확히 반영하는지 4항목 검증
- **미답변 감지**: 키워드 패턴 → DB 저장 → Slack 자동 알림

### ⚡ SSE Streaming
- 120자 선행 버퍼로 no_result 조기 감지 후 고정 문구 교체
- 고위험 질문 → 스트리밍 억제 → LLM Judge 사전 검증
- 일반 질문 → 실시간 스트리밍 + 사후 검증

### 🏢 Multi-Tenant
- `company_code` 기반 문서 공간 완전 격리
- 정규식 입력 검증 + 경로 조작 방지

### 🔐 Security
- Bearer API Key 인증 (HMAC 상수 시간 비교)
- 파일 업로드 크기/개수 제한
- company_code 정규식 검증 (Path Traversal 방지)
- XSS 방어 (html.escape)

---

## 👤 My Contributions

> **1인 개발** — 기획, 설계, 백엔드, 프론트엔드, AI 파이프라인, 인프라 전체 수행

| 영역 | 내용 |
|------|------|
| **RAG 파이프라인** | 하이브리드 검색 (BM25+벡터), RRF 병합, 복합 질문 분리, 컨텍스트 rewrite |
| **Multi-Agent** | LangGraph StateGraph 오케스트레이터, Self-Verifier, LLM Judge |
| **Prompt Engineering** | 범용 시스템 프롬프트, Prompt Caching, 할루시네이션 방지 규칙 |
| **Async API** | FastAPI SSE 스트리밍, 선행 버퍼 no_result 감지, 비동기 DB |
| **프론트엔드** | Next.js 16 + TypeScript, SSE 스트리밍 연동, Catppuccin 테마 |
| **보안** | Bearer 인증, HMAC 비교, 입력 검증, CORS, 파일 업로드 제한 |
| **품질 관리** | 코드 리뷰 38건 해결, 27개 테스트, CI/CD |
| **미답변 관리** | 감지 → DB 저장 → Slack 알림 루프 |

---

## 🛠 Tech Stack

| Category | Technology |
|----------|-----------|
| **Language** | Python 3.13, TypeScript |
| **Backend** | FastAPI (asyncio) + SSE |
| **Frontend** | Next.js 16 + Tailwind CSS |
| **LLM** | Claude Haiku 4.5 + GPT-4.1-mini (fallback) |
| **Embedding** | Google Gemini Embedding 2 (3072d) |
| **RAG** | LangChain, LangGraph |
| **Vector DB** | ChromaDB |
| **Keyword Search** | BM25 (rank-bm25) + kiwipiepy |
| **Database** | SQLite + SQLAlchemy (async) |
| **Migration** | Alembic |
| **Auth** | Bearer API Key + HMAC |
| **Caching** | Anthropic Prompt Caching |
| **Monitoring** | LangSmith |
| **Notification** | Slack SDK (async) |
| **Deploy** | Docker + docker-compose |
| **CI/CD** | GitHub Actions |

---

## 🚀 Quick Start

### Local

```bash
# 1. 환경 설정
cp .env.example .env
# .env에 ANTHROPIC_API_KEY, GOOGLE_API_KEY 입력

# 2. 백엔드
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# 3. 프론트엔드 (별도 터미널)
cd frontend
npm install
npm run dev
```

### Docker

```bash
cp .env.example .env
docker-compose up -d
```

- Frontend: http://localhost:3000
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat` | RAG 답변 (동기) |
| POST | `/chat/stream` | RAG 답변 (SSE 스트리밍) |
| POST | `/knowledge/ingest` | 텍스트 인덱싱 |
| POST | `/knowledge/ingest/files` | 파일 업로드 인덱싱 (PDF, DOCX, TXT, MD) |
| GET | `/knowledge/no-result` | 미답변 질문 목록 |
| POST/GET | `/companies` | 회사 CRUD |
| POST/GET | `/users` | 직원 CRUD |
| GET | `/health` | 헬스체크 |

---

## 📂 Project Structure

```
withbuddy-v2/
├── app/                         # FastAPI 백엔드
│   ├── main.py                  #   엔트리포인트 + CORS
│   ├── auth.py                  #   API Key 인증 (HMAC)
│   ├── config.py                #   환경 설정
│   ├── database.py              #   SQLAlchemy async
│   ├── models/                  #   DB 모델
│   ├── schemas/                 #   Pydantic 스키마
│   ├── routers/                 #   API 라우터
│   ├── services/                #   비즈니스 로직
│   │   ├── ingestion.py         #     문서 인덱싱
│   │   ├── file_parser.py       #     PDF/DOCX 파싱
│   │   ├── no_result.py         #     미답변 관리
│   │   └── slack_notifier.py    #     Slack 알림
│   └── ai/                      #   AI 레이어
│       ├── agents/orchestrator.py    # LangGraph Intent 분류
│       ├── chains/
│       │   ├── rag_chain.py          # 메인 RAG 파이프라인
│       │   ├── retriever.py          # 하이브리드 검색
│       │   ├── generator.py          # 답변 생성 + SSE
│       │   ├── verifier.py           # Self-Verifier + LLM Judge
│       │   └── query_processor.py    # 질문 분리, rewrite
│       ├── core/                     # LLM, 임베딩, 벡터스토어
│       └── prompts/system.py         # 시스템 프롬프트 + 캐싱
├── frontend/                    # Next.js 프론트엔드
│   └── src/
│       ├── app/                 #   페이지 (로그인, 채팅)
│       ├── components/          #   UI 컴포넌트
│       ├── lib/api.ts           #   API 클라이언트
│       └── types/               #   TypeScript 타입
├── tests/                       # 27개 테스트
├── alembic/                     # DB 마이그레이션
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml    # GitHub Actions CI
```

---

## ✅ Tests

```bash
pytest tests/ -v
# 27 passed
```

인증, company_code 검증, RRF 병합, 토크나이저, 미답변 감지, CRUD API

---

## 💡 v1 → v2 주요 변경점

| | v1 | v2 |
|---|---|---|
| **도메인** | HR 특화 | 범용 (도메인 비종속) |
| **서버** | AI 서버 분리 | FastAPI BE+AI 통합 |
| **DB** | 없음 (BE 의존) | SQLite + SQLAlchemy async |
| **프론트엔드** | React (팀 개발) | Next.js 16 (1인 개발) |
| **검색** | 벡터 검색 | 하이브리드 (BM25+벡터+RRF) |
| **품질 검증** | Self-Verifier | Self-Verifier + LLM Judge |
| **인증** | 없음 | Bearer API Key + HMAC |
| **보안** | 미적용 | 코드 리뷰 38건 반영 |
| **테스트** | E2E만 | 단위 + 통합 27개 |
| **모니터링** | LangSmith | LangSmith + Slack 알림 |
| **배포** | 수동 | Docker + CI/CD |

---

<div align="center">

**WithBuddy 2.0** · Built with Python, FastAPI, Next.js, LangGraph · 2026

</div>
