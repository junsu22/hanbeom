# 한범이(HanBeom) 버그 리스트

> 최종 업데이트: 2026-08-01

## 요약

| 심각도 | 건수 |
|--------|------|
| 높음 | 6건 |
| 중간 | 8건 |
| 낮음 | 2건 |
| **총계** | **16건** |

---

## 높음 (크래시 또는 심각한 오동작)

### BUG-01 카카오봇 응답이 항상 영어로만 나옴

- **파일**: `app/routers/kakao.py:54, 60`
- **원인**: `FIXED_RESPONSES["sensitive"]`가 영어 고정값을 사용. `get_msg()` 함수를 사용해야 함.
- **영향**: 한국 카카오 사용자에게 영어 응답 노출
- **수정**: `FIXED_RESPONSES[intent]` → `get_msg(intent, utterance)`

### BUG-03 check_chat_access 레이스 컨디션

- **파일**: `app/routers/billing.py:61-77`
- **원인**: 동시 요청 시 두 요청 모두 `log is None`을 보고 중복 레코드 생성 시도 → IntegrityError 500
- **영향**: 동시 요청 시 500 에러 또는 무료 한도 초과
- **수정**: `INSERT ... ON CONFLICT` 패턴 또는 `SELECT FOR UPDATE` 사용

### BUG-07 self_verify가 불명확 응답 시 관련 있음으로 오판정

- **파일**: `app/ai/chains/verifier.py:75`
- **원인**: LLM이 "YES"도 "NO"도 아닌 응답 시 `no_count`가 증가하지 않아 `0 < 2 = True` → 관련 있음
- **영향**: 관련 없는 문서로 답변 생성, 품질 저하
- **수정**: `return no_count < max_retries` → `return no_count == 0`

### BUG-08 태국어/일본어/중국어에 영어 응답 지시 삽입

- **파일**: `app/ai/chains/generator.py:42-44`
- **원인**: `is_english` 조건이 "한글 없고 알파벳 있으면 영어"로 판정. Python `isalpha()`가 유니코드 문자에도 True 반환
- **영향**: language 파라미터 없이 외국어 질문 시 영어로 답변
- **수정**: `any(c.isalpha() for c in question)` → `any('a' <= c.lower() <= 'z' for c in question)`

### BUG-15 contact.keywords가 NULL이면 크래시

- **파일**: `app/services/contacts.py:48`
- **원인**: `contact.keywords.split(",")` — keywords가 None이면 AttributeError
- **영향**: 미답변 처리 전체 실패 (슬랙봇, 카카오봇 모두)
- **수정**: `contact.keywords` → `(contact.keywords or "")`

### BUG-16 스트리밍에서 llm_judge가 모든 질문에 무조건 실행

- **파일**: `app/ai/chains/rag_chain.py:361`
- **원인**: `run_rag`(동기)는 `_is_high_risk` 체크 후 조건부 실행하지만, `run_rag_stream`은 무조건 실행
- **영향**: 모든 스트리밍 RAG 응답에 LLM 비용 2배 + 추가 지연
- **수정**: `if await _is_high_risk(question):` 조건으로 감싸기

---

## 중간 (잘못된 결과 또는 부분 오류)

### BUG-02 날씨/택시/장소 intent가 ChatLog에 항상 "rag"로 저장

- **파일**: `app/ai/chains/rag_chain.py`
- **원인**: 날씨/택시/장소 핸들러가 `yield {"__intent__": intent}` 없이 return
- **영향**: 통계 데이터 오류
- **수정**: 각 early return 경로에 intent 메타데이터 추가

### BUG-04 billing/status가 device UUID 무시

- **파일**: `app/routers/billing.py:93-109`
- **원인**: `check_chat_access`는 device UUID 우선 사용하지만, `billing_status`는 IP만 조회
- **영향**: 잔여 사용량 표시 불일치
- **수정**: `x_hb_device` 헤더를 `billing_status`에도 추가

### BUG-06 no-result-top 날짜 필터에 KST 미적용

- **파일**: `app/routers/dashboard.py:101`
- **원인**: `datetime.now()` (타임존 없음) vs stats의 KST 적용 불일치
- **영향**: 최대 9시간 오차
- **수정**: `datetime.now(_KST)` 적용

### BUG-09 택시 소요시간 80% 과대표시

- **파일**: `app/ai/chains/transport_handler.py`
- **원인**: OSRM `duration` (초 단위)에 `* 1.8` 배율 적용
- **영향**: 실제 10분 → 18분으로 표시
- **수정**: 배율 조정 또는 제거

### BUG-11 Slack 시크릿 미설정 시 슬랙봇 완전 차단

- **파일**: `app/routers/slack_bot.py:31`
- **원인**: `SLACK_SIGNING_SECRET` 없으면 `return False` → 모든 이벤트 403
- **영향**: 환경변수 미설정 시 슬랙봇 불작동
- **수정**: 의도적 동작이면 로그 경고 추가, 개발 모드면 bypass 옵션

### BUG-12 동기/스트리밍 장소 검색 동작 불일치

- **파일**: `app/ai/chains/rag_chain.py:119/185 vs 338`
- **원인**: `run_rag`는 카카오 결과를 바로 반환, `run_rag_stream`은 documents에 prepend
- **영향**: 같은 질문에 다른 응답 형태
- **수정**: 두 버전의 장소 검색 동작 통일

### BUG-14 EUC-KR txt 파일 업로드 시 파싱 실패

- **파일**: `app/services/file_parser.py:14`
- **원인**: `content.decode("utf-8")` — UTF-8 이외 인코딩 미지원
- **영향**: 한국어 EUC-KR 파일 업로드 불가
- **수정**: `errors="replace"` 또는 `chardet` 자동 감지

### BUG-17 재구독 시 access_token 미갱신

- **파일**: `app/routers/billing.py:199-202`
- **원인**: 기존 구독자 재결제 시 `status = "active"` 갱신만 하고 `access_token`은 유지
- **영향**: 유출된 토큰이 재결제로도 교체되지 않음
- **수정**: `sub.access_token = secrets.token_urlsafe(32)` 추가

---

## 낮음

### BUG-13 decompose_question JSON 파싱 실패 시 질문 분리 안 됨

- **파일**: `app/ai/chains/query_processor.py:45`
- **영향**: 복합 질문이 단일 질문으로 처리됨 (기능 저하)

### BUG-18 멀티 워커 배포 시 ChromaDB 동시 쓰기 충돌

- **파일**: `app/main.py:35-47`
- **영향**: 현재 단일 워커라 무관. 확장 시 주의 필요
