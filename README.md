<div align="center">

# WithBuddy v2

### Multi-tenant AI Knowledge Bot — RAG + Multi-Agent + SSE Streaming

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-asyncio-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Multi--Agent-8B5CF6?style=for-the-badge)
![Claude](https://img.shields.io/badge/Claude-Haiku-F59E0B?style=for-the-badge)
![ChromaDB](https://img.shields.io/badge/ChromaDB-VectorDB-E11D48?style=for-the-badge)

**조직의 내부 문서를 업로드하면, AI가 문서를 기반으로 정확한 답변을 제공합니다.**
**어떤 도메인이든 — 기술, 운영, 정책, 제품 — 문서만 있으면 동작합니다.**

</div>

---

## Architecture

```
사용자 질문
     │
     ▼
┌─────────────────────────┐
│  Intent 분류             │  LangGraph StateGraph
│  1회 LLM 호출            │  Intent + Clarifying 동시 판별
│  (JSON 출력)             │
└────────────┬────────────┘
             │ rag 경로
             ▼
┌─────────────────────────┐
│  하이브리드 검색          │  BM25 + 벡터 병렬 실행
│  쿼리 정규화·동의어 확장  │  복합 질문 자동 분리
│  RRF 점수 병합           │  멀티테넌트 격리
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│  Self-Verifier           │  문서 관련성 2회 판정
│  답변 생성 (SSE)         │  Prompt Caching 적용
│  LLM Judge               │  답변-문서 대조 검증
└────────────┬────────────┘
             │
             ▼
     SSE 스트리밍 응답
```

---

## Key Features

### Hybrid RAG Search
- **BM25 키워드 + 벡터 의미 검색** 병렬 실행 후 RRF 점수 병합
- `kiwipiepy` 한국어 형태소 분석으로 BM25 색인 품질 개선
- 복합 질문 자동 분리 → 서브쿼리별 병렬 검색 → dedup 병합
- 쿼리 정규화, 동의어 확장, 멀티턴 컨텍스트 rewrite

### Multi-Agent Orchestration
- LangGraph StateGraph 기반 Intent 분류
- 1회 LLM 호출로 Intent + Clarifying 동시 판별 (비용 최적화)
- Intent: `rag` / `chitchat` / `out_of_scope` / `sensitive` / `clarifying`

### Quality Assurance
- **Self-Verifier**: 문서 관련성 LLM 판정 (2회 연속 NO일 때만 차단, 오탐 방지)
- **LLM Judge**: 답변이 문서를 정확히 반영하는지 4항목 검증
- **미답변 감지**: 키워드 패턴 → DB 저장 → Slack 자동 알림

### SSE Streaming
- 120자 선행 버퍼로 no_result 조기 감지 후 고정 문구 교체
- 고위험 질문은 스트리밍 억제 → LLM Judge 사전 검증
- 비고위험 질문은 스트리밍 + 사후 검증

### Multi-Tenant
- `company_code` 기반 문서 공간 완전 격리
- 동일 인프라에서 복수 조직 독립 운영

### LLM Fallback
- 메인: Claude Haiku 4.5 (저렴, 빠름)
- 폴백: GPT-4.1-mini (Haiku 장애 시 자동 전환)

---

## Tech Stack

| Category | Technology |
|----------|-----------|
| **Language** | Python 3.13 |
| **LLM** | Claude Haiku 4.5 + GPT-4.1-mini (fallback) |
| **Embedding** | Google Gemini Embedding 2 (3072d) |
| **RAG Framework** | LangChain, LangGraph |
| **Vector DB** | ChromaDB |
| **Keyword Search** | BM25 (rank-bm25) + kiwipiepy |
| **API Server** | FastAPI (asyncio) + SSE |
| **Database** | SQLite + SQLAlchemy (async) |
| **Migration** | Alembic |
| **Frontend** | Streamlit |
| **Caching** | Anthropic Prompt Caching |
| **Monitoring** | LangSmith |
| **Notification** | Slack SDK (async) |
| **Auth** | Bearer API Key + HMAC |
| **Deploy** | Docker + docker-compose |

---

## Quick Start

### Local

```bash
# 1. 환경 설정
cp .env.example .env
# .env에 API 키 입력

# 2. 의존성 설치
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 3. 백엔드 실행
uvicorn app.main:app --port 8000

# 4. 프론트엔드 실행 (별도 터미널)
streamlit run streamlit_app.py
```

### Docker

```bash
cp .env.example .env
# .env에 API 키 입력
docker-compose up -d
```

- API: http://localhost:8000
- UI: http://localhost:8501
- API Docs: http://localhost:8000/docs

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/chat` | 동기 RAG 답변 |
| POST | `/chat/stream` | SSE 스트리밍 답변 |
| POST | `/knowledge/ingest` | 텍스트 인덱싱 |
| POST | `/knowledge/ingest/files` | 파일 업로드 인덱싱 (txt, md, pdf, docx) |
| GET | `/knowledge/no-result` | 미답변 질문 목록 |
| POST/GET | `/companies` | 회사 CRUD |
| POST/GET | `/users` | 직원 CRUD |
| GET | `/health` | 헬스체크 |

---

## Project Structure

```
withbuddy-v2/
├── app/
│   ├── main.py                  # FastAPI 엔트리포인트
│   ├── config.py                # 환경 설정
│   ├── auth.py                  # API 키 인증
│   ├── database.py              # SQLAlchemy async
│   ├── models/                  # DB 모델 (Company, User, NoResultQuestion)
│   ├── schemas/                 # Pydantic 스키마
│   ├── routers/                 # API 라우터
│   ├── services/                # 비즈니스 로직
│   │   ├── ingestion.py         #   문서 인덱싱
│   │   ├── file_parser.py       #   PDF/DOCX 파싱
│   │   ├── no_result.py         #   미답변 관리
│   │   └── slack_notifier.py    #   Slack 알림
│   └── ai/                      # AI 레이어
│       ├── agents/
│       │   └── orchestrator.py  #   LangGraph Intent 분류
│       ├── chains/
│       │   ├── rag_chain.py     #   메인 RAG 파이프라인
│       │   ├── retriever.py     #   하이브리드 검색 (BM25+벡터)
│       │   ├── generator.py     #   답변 생성 + SSE
│       │   ├── verifier.py      #   Self-Verifier + LLM Judge
│       │   └── query_processor.py #  질문 분리, 동의어, rewrite
│       ├── core/
│       │   ├── llm.py           #   LLM (Haiku + GPT 폴백)
│       │   ├── embeddings.py    #   Gemini Embedding 2
│       │   ├── vectorstore.py   #   ChromaDB + BM25 캐시
│       │   └── tokenizer.py     #   한국어 형태소 분석
│       └── prompts/
│           └── system.py        #   시스템 프롬프트 + 캐싱
├── streamlit_app.py             # Streamlit UI
├── alembic/                     # DB 마이그레이션
├── tests/                       # 27개 테스트
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## Tests

```bash
pytest tests/ -v
```

27개 테스트: API CRUD, 인증, company_code 검증, RRF 병합, 토크나이저, 미답변 감지

---

<div align="center">

**WithBuddy v2** · Built with Python, FastAPI, LangGraph · 2026

</div>
