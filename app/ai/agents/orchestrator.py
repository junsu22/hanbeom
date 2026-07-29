"""LangGraph StateGraph 기반 Intent 분류 + RAG 오케스트레이션.

Intent 분류와 RAG 파이프라인을 하나의 그래프로 통합.
1회 LLM 호출로 Intent + Clarifying 동시 판별 (비용 최적화).
"""

import json
from functools import lru_cache
from typing import TypedDict

from langgraph.graph import END, StateGraph

from app.ai.core.llm import get_llm

CLASSIFY_PROMPT = """Analyze the user message and return JSON only.

## 1. intent classification (must be one of the following)

chitchat: greetings, small talk, emotional expression, asking about the date, asking to confirm a previous answer
  e.g. "hi", "thanks", "I'm tired", "what day is it?", "are you sure?"

sensitive: questions that AI should not answer directly
  - requests for personal data, security violations, legal disputes (lawsuits/damages)
  - medical diagnosis, prescription, legal advice requiring a licensed professional
  ⚠️ Practical travel questions are NOT sensitive — classify as rag:
    "보험 없이 응급실 가면 얼마예요?" → travel cost info → rag
    "병원비 얼마예요?" → travel cost info → rag
    "밤에 카드 결제가 갑자기 안 돼요" → practical payment issue → rag
    "카드가 안 돼요" → payment troubleshooting → rag

out_of_scope: questions completely unrelated to Korea or Korean life
  - stock/investment picks, global weather, celebrity gossip unrelated to Korea
  - questions about countries or topics with no connection to Korean culture, life, or travel
  ⚠️ Any question about Korea — food, transport, culture, etiquette, admin, hidden spots, language, living tips — must be classified as rag, even if vague

rag: questions that can be answered from registered Korea-related documents (default)
  - Korean transport: subway, bus, T-money, taxi, KakaoMap
  - Korean food: restaurants, ordering, must-eat dishes, convenience stores
  - Korean culture & etiquette: tipping, drinking customs, age culture, manners
  - Korean admin: ARC (foreigner registration), bank account, health insurance, visa, SIM card
  - Hidden gems & travel spots: local neighborhoods, markets, hiking, cafés
  - Korean language tips: phrases, expressions
  - Any Korea life question, whether in English or Korean

clarifying: ONLY when a pronoun/reference has NO clear referent — i.e. it is literally impossible to know the topic.
  NEVER use clarifying just because multiple aspects of a topic could be discussed.
  NEVER use clarifying when the subject (food, place, transport, culture, expression) is identifiable.
  [clarifying ✓] "tell me about that" → no referent at all
  [clarifying ✓] "what about the thing you mentioned?" → no referent
  [rag ✓] "치킨 얼마예요?" → topic is chicken price → give a general price range directly
  [rag ✓] "지하철 얼마예요?" → topic is subway fare → answer directly
  [rag ✓] "앉자마자 그릴이 이미 뜨거워요?" → topic is Korean BBQ grill → answer directly
  [rag ✓] "고기구이 어떻게 해요?" → topic is clear → answer directly
  [rag ✓] "how do I use the subway?" → clear → answer directly
  [rag ✓] "회 먹어도 돼요?" → topic is raw fish → answer directly
  [rag ✓] "소주 얼마예요?" → topic is soju price → answer directly
  [rag ✓] "거의 다 왔어가 몇 분이에요?" → cultural expression about vague time → explain it directly
  [rag ✓] "눈치껏이 뭐예요?" → Korean expression → explain meaning directly
  [rag ✓] "우리가 남이가?가 뭐예요?" → Korean expression → explain meaning directly
  [rag ✓] "한 입만이 진짜 한 입이에요?" → Korean expression → explain cultural meaning directly
  [rag ✓] "X이 뭐예요?", "X가 무슨 뜻이에요?", "what does X mean?" with a Korean word/phrase → always rag
  Price questions ("얼마예요?", "how much?") always have a factual answer → always rag
  Korean expression questions about cultural meaning → always rag, never clarifying
  [rag ✓] "계산이 잘못됐어요" → restaurant/shop payment dispute → practical advice
  [rag ✓] "원하는 스타일 어떻게 설명해요?" → haircut/salon context → how to describe style
  [rag ✓] "카드 결제가 안 돼요" → payment troubleshooting → rag
  When in doubt → classify as rag, never clarifying

Priority order: chitchat > sensitive > out_of_scope > rag > clarifying

## 2. clarifying (only when intent == "clarifying")
Generate a clarifying_question in the same language as the user's message. Offer options.

## Output format (JSON only, no other text)
{{"intent": "rag", "clarifying_question": ""}}
{{"intent": "clarifying", "clarifying_question": "What are you curious about? ① A ② B"}}
{{"intent": "chitchat", "clarifying_question": ""}}

## Question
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
