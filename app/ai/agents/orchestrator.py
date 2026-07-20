"""LangGraph StateGraph 기반 Intent 분류 + RAG 오케스트레이션.

Intent 분류와 RAG 파이프라인을 하나의 그래프로 통합.
1회 LLM 호출로 Intent + Clarifying 동시 판별 (비용 최적화).
"""

import json
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.ai.core.llm import get_llm

CLASSIFY_PROMPT = """사용자 질문의 의도를 분류하고, 모호한 경우 명확화 질문을 생성하세요.

## 분류 기준
- rag: 조직 내부 지식 문서로 답할 수 있는 업무 관련 질문 (도메인 무관)
- chitchat: 인사, 잡담 등 지식 검색이 필요 없는 일상 대화
- out_of_scope: 조직 내부 지식과 무관한 외부 질문 (날씨, 뉴스, 일반 상식 등)
- sensitive: 개인정보, 보안, 법적 책임 등 AI가 직접 답하면 안 되는 민감한 질문
- clarifying: 질문이 너무 모호하거나 맥락이 부족하여 의미를 특정할 수 없는 경우

## 출력 형식 (JSON만 출력)
{{"intent": "분류값", "clarifying_question": "명확화 질문 (clarifying일 때만)"}}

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
        intents = ["rag", "chitchat", "out_of_scope", "sensitive", "clarifying"]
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
            "clarifying": END,
        },
    )

    return graph.compile()


_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_orchestrator_graph()
    return _graph


async def classify_intent(question: str) -> tuple[str, str]:
    """질문의 Intent를 분류한다.

    Returns:
        (intent, clarifying_question) 튜플
    """
    graph = _get_graph()
    result = await graph.ainvoke({"question": question, "intent": "", "clarifying_question": ""})
    return result["intent"], result["clarifying_question"]
