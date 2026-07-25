# 한범이 — 프로젝트 지침

## 프로젝트 목적

한국을 경험하러 온 외국인·유학생을 위한 AI 친구.
- 지하철, 음식, 예절, 숨은 명소, 행정 등 한국 생활 전반 도움
- iOS 출시 목표. 외국인 입에서 "OMG" 소리 나오게 만들기
- 개인 프로젝트 (junsu_Kim)

## 스택

- **AI**: FastAPI + LangGraph + ChromaDB + BM25 하이브리드 검색
- **LLM**: Claude Haiku (claude-haiku-4-5-20251001)
- **Vision**: Claude Vision — 메뉴판 OCR 분석
- **DB**: SQLite (hanbeom.db) + ChromaDB (chroma_data/)
- **서버 포트**: 8001

## 작업 규칙

- 코드는 최소한으로만 수정. 요청한 부분만.
- 커밋 메시지에 Co-Authored-By Claude 줄 추가 금지
- 기능별 브랜치 작업

## 지원 언어

EN · KR · JP · ZH · TH (UI 토글 순환)
백엔드는 사용자 입력 언어 자동 감지하여 응답.
