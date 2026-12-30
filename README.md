<div align="center">

# 🐯 한범이 (HanBeom)

### 한국을 경험하고 싶은 외국인을 위한 AI 친구

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-asyncio-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Intent--Routing-8B5CF6?style=for-the-badge)
![Claude](https://img.shields.io/badge/Claude-Haiku-F59E0B?style=for-the-badge)

**지하철, 음식, 예절, 숨은 명소 — 한국 생활 전반을 도와주는 AI 친구**

> ℹ️ **서비스 상태**: 라이브 서비스(hanbeom.kr)는 서버 비용 절감으로 현재 일시 중지된 상태입니다. 저장소의 코드와 문서는 그대로 보관되어 있으며, 로컬 실행 방법은 아래 [실행](#실행)을 참고하세요.

---

🥇 **SmolLaunchpad Daily Winners #1** — Aug 19, 2026 (57 upvotes)  
🥈 **Smol Startup Daily Winners #2** — Aug 23, 2026 (70 upvotes)

<a href="https://smolstartup.com/projects/hanbeom" target="_blank" title="Smol Startup Top 2 Daily Winner">
  <img src="https://smolstartup.com/smolstartup/images/badges/top2-light.svg" alt="Smol Startup Top 2 Daily Winner" style="width: 195px; height: auto;" />
</a>

</div>

---

## 기능

- **AI 채팅** — 한국 생활 질문에 RAG 기반 답변 (EN/KO/JA/ZH/TH/VI)
- **메뉴 OCR** — 한국 메뉴판 사진 → 음식 설명·맵기·알레르기·할랄 분석
- **다국어 UI** — 언어 토글 순환 (EN → KO → JA → ZH → TH → VI)

## 스택

| 영역 | 기술 |
|------|------|
| API | FastAPI + LangGraph |
| 검색 | ChromaDB + BM25 하이브리드 |
| LLM | Claude Haiku (claude-haiku-4-5-20251001) |
| Vision | Claude Vision (메뉴 OCR) |
| DB | SQLite + ChromaDB |

요청 흐름: LangGraph `StateGraph`의 단일 `classify` 노드가 1회 LLM 호출로 intent(rag / chitchat / sensitive / out_of_scope 등)를 분류·라우팅하고(`app/ai/agents/orchestrator.py`), 이후 의도별 핸들러와 하이브리드 검색(BM25 + Vector), Claude 응답 생성으로 이어집니다.

## 실행

```bash
# 의존성 설치
pip install -r requirements.txt

# 서버 시작 (포트 8001)
python -m uvicorn app.main:app --port 8001

# API 문서
http://localhost:8001/docs
```

## 환경변수

`.env.example` 복사 후 키 입력:

```bash
cp .env.example .env
```

필수: `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `JWT_SECRET_KEY`

## 로드맵

- [x] MVP 출시 및 Product Hunt / SmolLaunchpad 런칭
- [x] 실사용자 피드백 기반 기능 개선 (음성 대화, 문장 카드)
- [ ] GTM 채널 확장 — 게스트하우스/호스트 제휴, 유학생 커뮤니티 연계
- [ ] 사용자 제보 기반 커뮤니티 피드백 루프 공식화
- [ ] 사업자 등록 및 유료화 플랜 도입
