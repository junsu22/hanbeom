"""LangGraph StateGraph 기반 Intent 분류 + RAG 오케스트레이션.

Intent 분류와 RAG 파이프라인을 하나의 그래프로 통합.
1회 LLM 호출로 Intent + Clarifying 동시 판별 (비용 최적화).
"""

import json
from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.ai.core.llm import get_llm

CLASSIFY_PROMPT = """사용자 메시지를 분석하여 JSON으로만 반환하세요.

## 1. intent 분류 (반드시 아래 중 하나)

chitchat: 인사말, 잡담, 감정 표현, 오늘 날짜/요일 질문, 이전 답변에 대한 확인/출처 질문
  예) "안녕", "고마워", "힘들어", "오늘 몇일이야?", "이거 확실해요?", "출처가 뭐예요?"
  ⚠️ "대화가 안 돼", "메시지가 안 보내져" 같은 서비스 오류 문의는 out_of_scope로 분류

out_of_scope: 조직 내부 지식과 무관한 외부 질문
  - 개인 재무/투자/커리어 상담 (예: "주식 추천", "이직 조언")
  - 일상/취미/개인사 (예: "여행지 추천", "맛집 알려줘", "오늘 점심 뭐 먹을까요?")
  - 일반 상식/뉴스/날씨 (예: "오늘 날씨 어때?", "최근 뉴스 알려줘")
  ⚠️ 노동법/근로기준법 관련(퇴직금, 최저임금, 연차, 육아휴직 등)은 out_of_scope 절대 아님 → rag로 분류
  ⚠️ "점심시간이 몇 시예요?" 같은 회사 운영 정보는 rag로 분류. 메뉴/음식 추천만 out_of_scope

sensitive: AI가 직접 답하면 안 되는 민감한 질문
  - 개인정보 요청, 보안 위반 유도, 법적 책임이 따르는 질문
  - 소송/고소/손해배상/임금체불 등 법적 분쟁 관련
  ⚠️ 노동법/근로기준법 "제도" 질문은 sensitive 아님 → rag로 분류

communication: 말투 개선, 메일/메시지 작성, 커뮤니케이션 채널 추천
  - 말투 개선/검토: "이렇게 써도 돼?", "이 표현 어때?", "더 좋은 표현 있어?"
  - 메일/메시지 작성: "메일 써줘", "연차 신청 메일 써줘", "초안 작성해줘", "메일 어떻게 써?"
  - 채널 추천: "메일로 해야 해?", "슬랙으로 보내도 돼?", "대면으로 말해야 해?"
  - 어떻게 말해야 하는지: "어떻게 말해야 해", "뭐라고 해야", "어떻게 표현해"
  ⚠️ "메일", "이메일", "메시지 써", "초안" 중 하나라도 있으면 앞에 어떤 주제가 붙어도 communication
  ⚠️ "보안 USB 누구한테 받아?" 같은 물품 수령 대상 질문은 communication 아님 → rag
  ⚠️ "담당자 연락처 알려줘", "누구한테 물어봐요?" 같은 연락처 질문은 communication 아님 → rag

rag: 조직 내부 문서로 답할 수 있는 업무 관련 질문 (기본값, 도메인 무관)
  - 회사 규정/절차: 연차 신청, 경비 처리, IT장비, 계약서, 취업규칙 등
  - 복지혜택 문의: "복지카드 언제부터 써요?", "건강검진 지원돼요?", "경조금 얼마야?"
  ⚠️ 구어체 복지 질문도 rag: "밥값 나와?", "애 낳으면 뭐 줘?", "결혼하면 뭐 해줘?", "책 사면 돈 줘?", "병원비 나와?"
  - 근무 규정: "코어타임이 언제야?", "유연근무제 신청 방법", "재택근무 조건"
  - IT 환경/도구: MFA, VPN, 슬랙 채널, 계정 세팅, 소프트웨어 설치, 비밀번호 변경
  - 시설/주차: "주차 어디서 해?", "주차비 얼마야?", "회의실 예약 어떻게 해?"
  - 담당자 질문: "XX팀 담당자 누구야?", "연락처 알려줘", "누구한테 물어봐요?"
  - 온보딩: "첫날 준비 사항", "제출 서류", "출근 시간"
  - 불만이나 감정이 섞여있어도 회사 관련 실무 질문이면 rag
  ⚠️ 노동법/근로기준법(퇴직금, 최저임금, 연차, 육아휴직, 산재, 해고 등) → 반드시 rag

clarifying: intent가 rag인데 질문이 너무 모호하여 의미를 특정할 수 없는 경우에만 사용
  [모호한 질문 → clarifying]
  - "증명서 필요해요" → 재직/경력/원천징수 중 불명확
  - "정산이요" → 경비/식대/출장비 중 불명확
  [명확한 질문 → rag로 분류, clarifying 절대 금지]
  - "~있어요?", "~돼요?", "~알려줘" 형태는 모두 명확 → rag
  - "연차", "반차", "경조사비", "수습평가" 등 HR 제도 단어 단독 → 해당 주제 전반 안내 요청으로 명확 → rag
  - "경비 정산 어떻게 해요?", "법인카드 사용 후 어떻게 해요?" → 절차 질문으로 명확 → rag

판단 우선순위: chitchat > sensitive > out_of_scope > communication > clarifying > rag

## 2. clarifying 판단 (intent == "clarifying"일 때만)
모호한 질문이면 clarifying_question을 생성하세요. 존댓말, 선택지 제시.
명확한 질문이면 clarifying_question은 빈 문자열.

## 출력 형식 (JSON만, 다른 텍스트 절대 없음)
{{"intent": "rag", "clarifying_question": ""}}
{{"intent": "clarifying", "clarifying_question": "어떤 부분이 궁금하신가요? ① 신청 방법 ② 발생 기준 ③ 잔여 확인"}}
{{"intent": "chitchat", "clarifying_question": ""}}

## 질문
{question}"""


class OrchestratorState(TypedDict):
    question: str
    intent: str
    clarifying_question: str


async def _classify(state: OrchestratorState) -> dict:
    """1회 LLM 호출로 Intent + Clarifying 동시 판별."""
    llm = get_llm(temperature=0)
    response = await llm.ainvoke(
        [("human", CLASSIFY_PROMPT.format(question=state["question"]))]
    )

    content = response.content.strip()

    # JSON 파싱 (코드블록 제거)
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    try:
        parsed = json.loads(content)
        intent = parsed.get("intent", "rag")
        clarifying_question = parsed.get("clarifying_question", "")
    except (json.JSONDecodeError, AttributeError):
        # 파싱 실패 시 텍스트에서 intent 추출
        intents = ["rag", "chitchat", "out_of_scope", "sensitive", "communication", "clarifying"]
        intent = "rag"
        for i in intents:
            if i in content:
                intent = i
                break
        clarifying_question = ""

    return {"intent": intent, "clarifying_question": clarifying_question}


def _route_intent(state: OrchestratorState) -> str:
    """Intent에 따라 다음 노드를 결정."""
    return state["intent"]


def build_orchestrator_graph() -> StateGraph:
    """Intent 분류 StateGraph를 빌드한다."""
    graph = StateGraph(OrchestratorState)

    graph.add_node("classify", _classify)

    graph.set_entry_point("classify")
    graph.add_conditional_edges(
        "classify",
        _route_intent,
        {
            "rag": END,
            "chitchat": END,
            "out_of_scope": END,
            "sensitive": END,
            "communication": END,
            "clarifying": END,
        },
    )

    return graph.compile()


@lru_cache(maxsize=1)
def _get_graph():
    return build_orchestrator_graph()


async def classify_intent(question: str) -> tuple[str, str]:
    """질문의 Intent를 분류한다.

    Returns:
        (intent, clarifying_question) 튜플
    """
    graph = _get_graph()
    result = await graph.ainvoke({"question": question, "intent": "", "clarifying_question": ""})
    return result["intent"], result["clarifying_question"]
