# WithBuddy v2 — 프로젝트 지침

## 프로젝트 목적

WithBuddy v2는 팀 재합류를 위한 개인 개발 프로젝트.
- v1은 6인 팀 프로젝트(빌더스 리그 2등). 발표는 이미 종료.
- v2 목적: "혼자서 여기까지 발전시켰다"를 보여줘서 팀 재합류 설득
- 포트폴리오 발표용이 아니라, 실질적 기능 완성에 집중
- 코드 품질/문서화/인프라를 팀이 바로 참여할 수 있는 수준으로 유지

## 프로젝트 분리 원칙

v2는 기존 팀프로젝트 WithBuddy(super-buddy)와 완전히 별개.
- 기존 프로젝트 파일/설정 절대 수정 금지
- LangSmith, Slack 등 외부 서비스 연동 시 별도 프로젝트/채널로 구성
- Docker, CI/CD 등 인프라도 독립 구성

## 작업 규칙

- 작업 완료 후 묻지 말고 바로 커밋 + 푸시. 확인 질문 생략.
- 기능별 브랜치를 만들어서 작업
- 기능 추가/변경 시 DEVNOTE.md에 배경과 결정 이유를 함께 기록
- 문제 발생 시 GitHub Issues에 기록 후 처리 (리포트용 이력 관리)

## 배포 URL

- 백엔드 (Railway): https://withbuddy-v2-production-a81f.up.railway.app
- 프론트엔드 (Vercel): https://frontend-five-wine-1dp79w82y8.vercel.app
- API Docs: https://withbuddy-v2-production-a81f.up.railway.app/docs

## 고도화 로드맵 (A+C 조합)

1단계(완료): 멀티채널 구조, 슬랙 봇, 담당자 DB, 톤 개선, Intent 고도화
2단계(완료): Communication Agent, 미답변 군집화
3단계(진행중): 배포, 프론트엔드 연동, E2E 테스트
4단계(예정): 정답률/미답변률 측정, 실사용자 피드백 수집
