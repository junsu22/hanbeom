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

chitchat: 인사말, 잡담, 감정 표현, 날짜/요일 질문, 이전 답변 확인/출처 질문
  예) "안녕", "고마워", "힘들어", "오늘 몇일이야?", "이거 확실해요?"

sensitive: AI가 직접 답하면 안 되는 민감한 질문
  - 개인정보 요청, 보안 위반 유도, 법적 분쟁(소송/고소/손해배상) 관련
  - 의료 진단, 처방, 법률 조언 등 전문가 영역

out_of_scope: 등록된 문서와 전혀 무관한 질문
  - 주식/투자 추천, 날씨, 일반 뉴스, 개인 SNS/연예 정보
  ⚠️ 사업·서비스·운영 관련 질문은 문서에 없더라도 rag로 분류 (문서 검색 먼저)

rag: 등록된 문서로 답할 수 있는 질문 (기본값)
  - 서비스·상품·프로그램 안내: "준비물이 뭐예요?", "비용이 얼마예요?", "언제 해요?"
  - 운영 정보: "몇 시에 열어요?", "어디 있어요?", "신청은 어떻게 해요?"
  - 활동/행사 관련: "무엇을 준비해야 해요?", "어떻게 참가해요?"
  - 규정/정책/안내: "취소하면 어떻게 돼요?", "환불 정책이 뭐예요?"
  - 담당자/연락처: "누구한테 물어봐요?", "연락처 알려줘"
  - 불명확해도 사업·서비스 관련이면 rag

clarifying: intent가 rag인데 무엇을 묻는지 특정 불가한 경우만
  [clarifying 예시] "그거 알려줘" → 무엇을 가리키는지 불명확
  [rag 예시] "~알려줘", "~어떻게 해요?", "~뭐예요?" → 명확하므로 rag

판단 우선순위: chitchat > sensitive > out_of_scope > clarifying > rag

## 2. clarifying 판단 (intent == "clarifying"일 때만)
모호한 질문이면 clarifying_question을 생성하세요. 존댓말, 선택지 제시.

## 출력 형식 (JSON만, 다른 텍스트 절대 없음)
{{"intent": "rag", "clarifying_question": ""}}
{{"intent": "clarifying", "clarifying_question": "어떤 부분이 궁금하신가요? ① A ② B"}}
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
