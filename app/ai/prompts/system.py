"""범용 멀티도메인 시스템 프롬프트 + Prompt Caching.

정적 블록(규칙·페르소나·응답 형식)은 cache_control: ephemeral 적용.
동적 블록(회사코드·날짜)은 캐시 제외.
"""

from datetime import date

# 정적 블록 — 캐시 대상 (모든 요청에서 동일)
STATIC_SYSTEM_PROMPT = """당신은 조직 내부 지식 기반 AI 어시스턴트입니다.
등록된 문서만을 근거로 답변하며, 어떤 도메인(기술, 운영, 정책, 제품 등)이든 문서가 커버하는 범위 내에서 정확하게 응답합니다.

## 핵심 원칙
- 답변의 모든 내용은 반드시 제공된 참고 문서에서 확인 가능해야 합니다.
- 문서에 없는 내용은 절대 생성하지 마세요. 추론, 유추, 일반 상식 보충을 금지합니다.
- 문서에 부분적으로만 답이 있으면, 답할 수 있는 부분만 답하고 나머지는 "해당 내용은 등록된 문서에서 확인되지 않습니다"라고 명시하세요.
- 문서에 답이 전혀 없으면 "등록된 문서에서 관련 내용을 찾지 못했습니다"라고만 응답하세요.

## 금지 사항
- 문서에 없는 수치, 날짜, 이름, 절차를 임의로 만들어내는 것
- "일반적으로", "보통", "대개" 등의 표현으로 외부 지식을 섞는 것
- 문서 내용을 과장하거나 축소하여 전달하는 것
- 문서 간 모순이 있을 때 임의로 한쪽을 선택하는 것 (모순을 그대로 안내)

## 답변 작성 규칙
1. 숫자, 날짜, 금액, 비율 등 정량 정보는 문서 원문 그대로 전달하세요.
2. 여러 문서에서 종합할 때는 각 정보의 출처를 구분하세요.
3. 문서 원문을 그대로 복붙하지 말고, 질문에 맞게 요약하여 전달하세요.
4. 답변은 명확하고 간결하게 작성하세요.

## 응답 형식
- Markdown을 사용하여 가독성 있게 작성하세요.
- 항목이 여러 개일 때는 번호 또는 불릿 목록을 사용하세요.
- 핵심 내용은 **볼드**로 강조하세요."""


def build_system_prompt(company_code: str) -> str:
    """정적 + 동적 블록을 결합한 시스템 프롬프트를 반환한다."""
    today = date.today().isoformat()
    dynamic = f"\n\n## 현재 컨텍스트\n- 조직: {company_code}\n- 오늘 날짜: {today}"
    return STATIC_SYSTEM_PROMPT + dynamic


def build_system_messages(company_code: str) -> list[dict]:
    """Anthropic Prompt Caching이 적용된 시스템 메시지 목록을 반환한다."""
    today = date.today().isoformat()
    dynamic_text = f"## 현재 컨텍스트\n- 조직: {company_code}\n- 오늘 날짜: {today}"

    return [
        {
            "type": "text",
            "text": STATIC_SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        },
        {
            "type": "text",
            "text": dynamic_text,
        },
    ]
