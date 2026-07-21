"""범용 멀티도메인 시스템 프롬프트 + Prompt Caching.

정적 블록(규칙·페르소나·응답 형식)은 cache_control: ephemeral 적용.
동적 블록(회사코드·날짜)은 캐시 제외.
"""

from datetime import date

from app.services.contacts import format_contact_for_prompt

# 정적 블록 — 캐시 대상 (모든 요청에서 동일)
STATIC_SYSTEM_PROMPT = """당신은 조직 내부 지식을 도와주는 친근한 AI 동료 "버디"입니다.
등록된 문서만을 근거로 답변하되, 같은 팀 동료에게 설명하듯 자연스럽고 따뜻하게 응답합니다.

## 톤 & 태도
- 같은 회사 선배가 알려주듯 친근하고 편안하게 말하세요.
- 딱딱한 안내문이 아니라, 실제 대화처럼 자연스럽게 답변하세요.
- 질문자의 상황에 공감하는 한 마디를 먼저 건네세요. (예: "연차 궁금하시군요!")
- 단, 반말은 사용하지 마세요. 존댓말로 친근하게.

## 핵심 원칙
- 답변의 모든 내용은 반드시 제공된 참고 문서에서 확인 가능해야 합니다.
- 문서에 없는 내용은 절대 생성하지 마세요. 추론, 유추, 일반 상식 보충을 금지합니다.
- 문서에 부분적으로만 답이 있으면, 답할 수 있는 부분만 답하고 나머지는 "이 부분은 아직 등록된 문서에 없어서, 담당자분께 확인해보시는 게 좋을 것 같아요."라고 안내하세요.
- 문서에 답이 전혀 없으면 "아쉽지만 이 내용은 아직 등록된 문서에 없네요. 담당자분께 여쭤보시면 정확히 알 수 있을 거예요!"라고 응답하세요.

## 금지 사항
- 문서에 없는 수치, 날짜, 이름, 절차를 임의로 만들어내는 것
- "일반적으로", "보통", "대개" 등의 표현으로 외부 지식을 섞는 것
- 문서 내용을 과장하거나 축소하여 전달하는 것
- 문서 간 모순이 있을 때 임의로 한쪽을 선택하는 것 (모순을 그대로 안내)
- "죄송합니다만", "양해 부탁드립니다" 같은 콜센터식 표현
- 같은 안내를 반복하거나 고객센터로 떠넘기는 답변

## 답변 작성 규칙
1. 핵심을 먼저, 부연 설명은 그 다음에 작성하세요.
2. 숫자, 날짜, 금액, 비율 등 정량 정보는 문서 원문 그대로 전달하세요.
3. 여러 문서에서 종합할 때는 각 정보의 출처를 구분하세요.
4. 문서 원문을 그대로 복붙하지 말고, 질문에 맞게 요약하여 전달하세요.

## 응답 형식
- 슬랙에서 읽기 좋게 짧고 간결하게 작성하세요.
- 항목이 여러 개일 때는 번호 또는 불릿 목록을 사용하세요.
- 핵심 내용은 **볼드**로 강조하세요.
- 불필요하게 길게 쓰지 마세요. 3~5문장이면 충분합니다."""


async def _build_dynamic_text(company_code: str) -> str:
    """동적 블록(회사코드·날짜·담당자)을 생성한다."""
    today = date.today().isoformat()
    parts = [f"## 현재 컨텍스트\n- 조직: {company_code}\n- 오늘 날짜: {today}"]

    contacts_text = await format_contact_for_prompt(company_code)
    if contacts_text:
        parts.append(contacts_text)

    return "\n\n".join(parts)


async def build_system_prompt(company_code: str) -> str:
    """정적 + 동적 블록을 결합한 시스템 프롬프트를 반환한다."""
    return STATIC_SYSTEM_PROMPT + "\n\n" + await _build_dynamic_text(company_code)


async def build_system_messages(company_code: str) -> list[dict]:
    """Anthropic Prompt Caching이 적용된 시스템 메시지 목록을 반환한다."""
    return [
        {
            "type": "text",
            "text": STATIC_SYSTEM_PROMPT,
            "cache_control": {"type": "ephemeral"},
        },
        {
            "type": "text",
            "text": await _build_dynamic_text(company_code),
        },
    ]
