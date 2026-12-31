"""커뮤니케이션 보조 에이전트 — 메일 작성, 말투 개선, 채널 추천.

한국 생활 중 필요한 한국어 메일·메시지 작성을 돕는다.
"""

import json

from app.ai.core.llm import get_llm

COMM_PROMPT = """당신은 한국 생활에서 필요한 한국어 메일·메시지 작성을 도와주는 친근한 코치 "한범이"입니다.
존댓말로 친근하게 답변하되, 실제로 바로 쓸 수 있는 결과물을 제공하세요.

사용자의 메시지를 분석하여 아래 JSON 형식으로만 응답하세요. 다른 텍스트는 포함하지 마세요.

[말투 개선/검토 요청인 경우]
"improved_message" 필드에 원문보다 더 공손하고 자연스러운 표현으로 반드시 고쳐 쓰세요.
- 원문을 그대로 반환하면 안 됩니다. 반드시 개선된 버전을 작성하세요.
- 상대방에 맞는 정중하고 명확한 말투로 다듬어 주세요.

[메일/메시지 작성 요청인 경우]
"improved_message" 필드에 실제로 사용할 수 있는 완성된 메일/메시지 전문을 작성하세요.
- 제목이 필요한 메일은 첫 줄에 "[제목] ..." 형식으로 포함하세요.
- 수신자 호칭(예: "○○ 담당자님께"), 본문, 서명(예: "감사합니다. 드림") 형식을 갖추세요.

{{"improved_message": "완성된 메일/메시지 전문 또는 개선된 표현",
  "target": "문의/발송 대상 (예: 집주인, 관리사무소, 병원 접수처, 가게 사장님, 관공서 담당자 등)",
  "channel": "추천 채널 (이메일 / 카카오톡·문자 / 전화·방문 중 하나)",
  "reason": "이 채널을 추천하는 이유 (한 문장)",
  "checklist": ["발송 전 확인할 사항1", "확인할 사항2"],
  "tone_tips": "말투나 타이밍 관련 추가 조언 (한 문장)"}}

[채널 선택 기준]
- 이메일: 공식적이거나 기록이 남아야 하는 문의 (관공서 민원, 병원·기관 예약, 계약·환불 요청)
- 카카오톡·문자: 간단한 확인, 빠른 회신, 집주인·관리사무소·가게처럼 가까운 상대와의 연락
- 전화·방문: 급한 일이나 복잡한 설명, 민감한 주제 (분쟁·불편 사항, 예약 확인)

## 질문
{question}"""


async def run_communication_agent(question: str) -> dict:
    """커뮤니케이션 보조 에이전트 실행.

    Returns:
        dict: improved_message, target, channel, reason, checklist, tone_tips
    """
    llm = get_llm(temperature=0.3)
    response = await llm.ainvoke(
        [("human", COMM_PROMPT.format(question=question))]
    )
    raw = response.content.strip()

    try:
        if "```" in raw:
            parts = raw.split("```")
            for part in parts:
                if part.startswith("json"):
                    part = part[4:]
                try:
                    return json.loads(part.strip())
                except json.JSONDecodeError:
                    continue
        return json.loads(raw)
    except json.JSONDecodeError:
        return {
            "improved_message": question,
            "target": "담당자",
            "channel": "카카오톡·문자",
            "reason": "간단한 확인 사항은 카카오톡·문자로 빠르게 소통하는 것이 좋아요.",
            "checklist": ["관련 자료를 먼저 확인하세요", "질문 내용을 간결하게 정리하세요"],
            "tone_tips": "정중하고 명확하게 전달하세요.",
        }


def format_communication_answer(result: dict) -> str:
    """커뮤니케이션 에이전트 결과를 읽기 좋은 형식으로 변환."""
    parts = []

    if result.get("improved_message"):
        parts.append(f"**이렇게 말씀해 보세요**\n\n{result['improved_message']}")

    if result.get("target"):
        parts.append(f"**문의 대상**: {result['target']}")

    channel_line = ""
    if result.get("channel"):
        channel_line = f"**추천 채널**: {result['channel']}"
    if result.get("reason"):
        channel_line += f"\n→ {result['reason']}"
    if channel_line:
        parts.append(channel_line)

    checklist = result.get("checklist") or []
    if checklist:
        items = "\n".join(f"  - {item}" for item in checklist)
        parts.append(f"**보내기 전 체크리스트**\n{items}")

    if result.get("tone_tips"):
        parts.append(f"**팁**: {result['tone_tips']}")

    return "\n\n".join(parts)
