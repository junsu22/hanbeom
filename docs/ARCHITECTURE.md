# 한범이(HanBeom) 아키텍처 & 기술 문서

> 한국을 방문하거나 거주하는 외국인을 위한 AI 어시스턴트
> 최종 업데이트: 2026-08-01

---

## 1. 기술 스택

### Backend
| 기술 | 버전 | 용도 |
|------|------|------|
| FastAPI | ≥0.115.0 | 비동기 REST API |
| Uvicorn | ≥0.34.0 | ASGI 서버 |
| SQLAlchemy | ≥2.0.0 | ORM (비동기) |
| aiosqlite | ≥0.21.0 | SQLite 드라이버 |
| asyncpg | ≥0.30.0 | PostgreSQL 드라이버 |
| Alembic | - | DB 마이그레이션 |
| python-jose | ≥3.3.0 | JWT 인증 |
| bcrypt | ≥4.0.0 | 비밀번호 해싱 |
| httpx | ≥0.27.0 | 비동기 HTTP 클라이언트 |
| SSE Starlette | ≥2.3.0 | 스트리밍 |

### AI / LLM
| 기술 | 버전 | 용도 |
|------|------|------|
| Claude Haiku 4.5 | - | 메인 LLM (답변 생성, Intent 분류, Vision OCR) |
| GPT-4.1-mini | - | 폴백 LLM |
| LangChain | ≥0.3.25 | LLM 통합 프레임워크 |
| LangGraph | ≥0.4.0 | 상태 머신 기반 파이프라인 |
| ChromaDB | ≥1.0.0 | 벡터 데이터베이스 |
| Google GenAI Embedding | - | 문서 임베딩 |
| rank-bm25 | ≥0.2.2 | 키워드 검색 |

### Frontend
| 기술 | 버전 | 용도 |
|------|------|------|
| Next.js | 16.2.10 | SSR 프레임워크 |
| React | 19.2.4 | UI 라이브러리 |
| TypeScript | ^5 | 타입 안정성 |
| Tailwind CSS | ^4 | 스타일링 |

### 인프라
| 기술 | 용도 |
|------|------|
| Docker | 컨테이너화 (Python 3.11-slim) |
| Railway | 클라우드 배포 |
| GitHub Actions | CI/CD |
| Paddle | 결제 |

---

## 2. 시스템 아키텍처

```
┌─────────────────────────────────────────────────┐
│           클라이언트 (3채널)                      │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
│  │ 웹(Next)│  │ Slack   │  │ 카카오톡 │         │
│  └────┬────┘  └────┬────┘  └────┬────┘         │
└───────┼─────────────┼───────────┼───────────────┘
        │             │           │
        ▼             ▼           ▼
┌─────────────────────────────────────────────────┐
│              FastAPI 백엔드                       │
│                                                  │
│  ┌──────────────────────────────────────┐        │
│  │ 미들웨어: CORS, 보안헤더, Rate Limit │        │
│  └──────────────────────────────────────┘        │
│                                                  │
│  ┌──────────────────────────────────────┐        │
│  │ 라우터 (12개)                        │        │
│  │ auth, chat, billing, menu, knowledge │        │
│  │ slack, kakao, company, user,         │        │
│  │ dashboard, contact, feedback         │        │
│  └──────────┬───────────────────────────┘        │
│             │                                    │
│  ┌──────────▼───────────────────────────┐        │
│  │          AI 파이프라인               │        │
│  │                                      │        │
│  │  Intent분류 → 핸들러 → 검색 → 생성  │        │
│  │       ↓         ↓        ↓      ↓   │        │
│  │  LangGraph  날씨/택시  BM25   Claude │        │
│  │             장소/교통  Vector  Haiku  │        │
│  │                        RRF           │        │
│  └──────────────────────────────────────┘        │
│             │                                    │
│  ┌──────────▼───────────────────────────┐        │
│  │          데이터 계층                  │        │
│  │  SQLite/PostgreSQL │ ChromaDB │ BM25 │        │
│  └──────────────────────────────────────┘        │
└─────────────────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────────────────┐
│              외부 API                            │
│  Anthropic │ Kakao Maps │ Open-Meteo │ Paddle   │
│  Google AI │ Slack API  │ OSRM                   │
└─────────────────────────────────────────────────┘
```

---

## 3. AI 파이프라인 상세

```
사용자 질문
    │
    ▼
[1] 전처리
    ├─ 숫자 입력 → 이전 선택지 치환
    └─ GPS 역지오코딩 → 동네명
    │
    ▼
[2] 특수 쿼리 감지 (LLM 불필요)
    ├─ 택시 요금 → OSRM + 요금 계산
    ├─ 대중교통 → 고정 요금표
    ├─ 길찾기 → Google/Naver Maps 딥링크
    ├─ 날씨 → Open-Meteo API
    └─ 장소 검색 → Kakao Local API
    │
    ▼ (일반 질문)
[3] Intent 분류 (Claude Haiku 1회)
    ├─ chitchat → LLM 잡담 응답
    ├─ communication → 담당자 연결
    ├─ sensitive → 고정 응답 (5개 언어)
    ├─ out_of_scope → 고정 응답
    └─ rag → 계속
    │
    ▼
[4] 쿼리 처리
    ├─ 멀티턴 rewrite (대화 맥락 반영)
    └─ 복합 질문 분리 (최대 3개 서브쿼리)
    │
    ▼
[5] 하이브리드 검색
    ├─ BM25 키워드 검색
    ├─ 벡터 의미 검색 (ChromaDB)
    └─ RRF 병합 → 상위 5개 문서
    │
    ▼
[6] Self-Verify (문서 관련성 2회 검증)
    │
    ▼
[7] 답변 생성 (Claude Haiku + Prompt Caching)
    ├─ 시스템 프롬프트 (한범이 페르소나)
    ├─ 대화 히스토리 (최근 10턴)
    ├─ 참고 문서 + 질문
    └─ SSE 스트리밍 (선행 버퍼 120자)
    │
    ▼
[8] LLM Judge (고위험 질문만)
    │
    ▼
[9] 사후 처리
    ├─ 미답변 감지 → DB 저장 + Slack 알림
    └─ ChatLog 저장
```

---

## 4. API 엔드포인트

### 인증
| Method | Path | Auth | 설명 |
|--------|------|------|------|
| POST | /auth/signup | - | 회원가입 |
| POST | /auth/login | - | 로그인 |
| GET | /auth/me | JWT | 내 정보 |

### 채팅
| Method | Path | Auth | 설명 |
|--------|------|------|------|
| POST | /chat | Optional JWT + Billing | 동기 답변 |
| POST | /chat/stream | Optional JWT + Billing | SSE 스트리밍 |
| GET | /chat/history | JWT | 대화 이력 |

### 결제
| Method | Path | Auth | 설명 |
|--------|------|------|------|
| GET | /billing/config | - | Paddle 설정 |
| GET | /billing/status | Optional Token | 사용량 조회 |
| POST | /billing/checkout | - | 결제 링크 생성 |
| POST | /billing/webhook | Paddle HMAC | 웹훅 처리 |
| GET | /billing/recover | API Key | 토큰 복구 |
| GET | /billing/activate | - | 결제 후 토큰 발급 |

### 기능
| Method | Path | Auth | 설명 |
|--------|------|------|------|
| POST | /menu/analyze | - | 메뉴판 OCR 분석 |
| POST | /knowledge/ingest | API Key | 텍스트 인덱싱 |
| POST | /knowledge/ingest/files | API Key | 파일 업로드 인덱싱 |
| GET | /dashboard/stats | API Key | 통계 |
| GET | /dashboard/no-result-top | API Key | 미답변 TOP5 |
| POST | /feedback | - | 피드백 제출 |
| GET | /feedback | API Key | 피드백 조회 |

### 외부 채널
| Method | Path | Auth | 설명 |
|--------|------|------|------|
| POST | /slack/events | Slack HMAC | Slack 이벤트 |
| POST | /kakao/webhook | Secret (선택) | 카카오 스킬 |

### 시스템
| Method | Path | 설명 |
|--------|------|------|
| GET | /health | 헬스체크 |
| GET | / | 랜딩 페이지 |
| GET | /app | 채팅 UI |

---

## 5. 데이터 모델

### users
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| email | UNIQUE | 이메일 |
| name | STRING | 이름 |
| password_hash | STRING | bcrypt 해시 |
| role | STRING | user / admin |
| company_id | FK→companies | 회사 |

### companies
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| code | UNIQUE | 회사 코드 (hanbeom, abc_school) |
| name | STRING | 회사명 |

### chat_logs
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| question | TEXT | 질문 |
| answer | TEXT | 답변 |
| intent | STRING | rag/chitchat/sensitive/... |
| company_code | INDEX | 회사 코드 |
| is_no_result | BOOLEAN | 미답변 여부 |
| user_id | FK→users (nullable) | 사용자 |

### usage_log
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| ip_address | INDEX | IP 또는 device UUID |
| usage_date | INDEX | 날짜 |
| count | INTEGER | 일일 사용 횟수 |
| UNIQUE | (ip_address, usage_date) | - |

### subscription
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| email | UNIQUE | 구독자 이메일 |
| stripe_customer_id | UNIQUE | Paddle 고객 ID |
| stripe_subscription_id | UNIQUE | Paddle 구독 ID |
| status | STRING | active/canceled |
| access_token | UNIQUE | 무제한 액세스 토큰 |

### contacts
| 컬럼 | 타입 | 설명 |
|------|------|------|
| id | PK | - |
| company_code | INDEX | 회사 코드 |
| department | STRING | 부서 |
| name | STRING | 이름 |
| keywords | TEXT | 쉼표 구분 키워드 |
| channel_type | STRING | SLACK/EMAIL/PHONE |
| is_default | BOOLEAN | 기본 담당자 |

### 벡터 저장소 (ChromaDB)
| 필드 | 설명 |
|------|------|
| id | UUID |
| page_content | 청크 텍스트 |
| embedding | Google GenAI 임베딩 |
| metadata.company_code | 회사별 격리 |
| metadata.source | 원본 파일명 |
| metadata.content_hash | SHA256 중복 감지 |

---

## 6. 외부 API

| API | 용도 | 인증 |
|-----|------|------|
| Anthropic Claude | LLM 답변 생성, Intent 분류, Vision OCR | API Key |
| Google GenAI | 문서 임베딩 | API Key |
| OpenAI GPT | LLM 폴백 | API Key (선택) |
| Kakao Maps | 역지오코딩, 장소 검색, 지오코딩 | REST API Key |
| Open-Meteo | 날씨 조회 (3일 예보) | 무료 |
| OSRM | 택시 경로 계산 | 무료 |
| Paddle | 결제 처리 | API Key + HMAC |
| Slack | 봇 메시지, 미답변 알림 | Bot Token |

---

## 7. 배포

### Railway 설정 (railway.toml)
```toml
[build]
builder = "DOCKERFILE"

[deploy]
healthcheckPath = "/health"
healthcheckTimeout = 30
restartPolicyType = "ON_FAILURE"
restartPolicyMaxRetries = 3
```

### Docker (비루트 실행)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY data/ data/
RUN addgroup --system app && adduser --system --ingroup app app
USER app
CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
```

### CI/CD (GitHub Actions)
- main push/PR → pytest + 모듈 로딩 검증
- Railway 자동 배포 (main push 시)

---

## 8. 지식 베이스 콘텐츠

```
data/content/
├── 01_transportation.txt    교통 (지하철, 버스, T-money, 택시)
├── 02_food.txt              음식 (길거리, 편의점, 고기, 치킨)
├── 03_money.txt             환전, 은행, 송금
├── 04_communication.txt     전화, 인터넷, SIM
├── 05_healthcare.txt        병원, 약국, 건강보험
├── 06_visa_immigration.txt  ARC, 비자
├── 07_shopping.txt          쇼핑, 환불
├── 08_culture_etiquette.txt 예절, 나이 문화
├── 09_accommodation.txt     숙박, 월세
├── 10_emergency_safety.txt  응급, 안전
├── 11_restaurant_survival.txt 식당 이용법
├── 12_practical_daily.txt   편의점, 세탁, 일상
├── 13_scam_prevention.txt   사기 예방
├── 14_entertainment.txt     영화관, 카페, 노래방
└── 15_korean_phrases.txt    자주 쓰는 한국어
```

### 인덱싱 파이프라인
```
파일 → 텍스트 추출 → 청킹(800토큰/100오버랩)
→ SHA256 중복 감지 → ChromaDB 저장 + BM25 인덱스 재구축
```

---

## 9. 주요 설정값

| 파라미터 | 값 | 설명 |
|---------|-----|------|
| chunk_size | 800 | 문서 청킹 크기 |
| chunk_overlap | 100 | 청크 간 겹침 |
| top_k | 5 | 검색 결과 수 |
| rrf_k | 60 | RRF 병합 계수 |
| temperature | 0 | LLM 결정론적 모드 |
| FREE_DAILY_LIMIT | 20 | 무료 일일 제한 |
| JWT_EXPIRE_MINUTES | 1440 | JWT 유효 24시간 |
| MAX_FILE_SIZE | 10MB | 업로드 파일 크기 |
| MAX_FILES | 20 | 동시 업로드 수 |

---

## 10. 다국어 지원

| 언어 | 코드 | 지원 범위 |
|------|------|----------|
| English | en | 전체 |
| 한국어 | ko | 전체 |
| 日本語 | ja | 전체 |
| 中文 | zh | 전체 |
| ภาษาไทย | th | 전체 |
| Tiếng Việt | vi | 부분 (언어 지시만) |
