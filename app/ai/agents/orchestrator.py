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

chitchat: greetings, small talk, emotional expression, asking about the date, asking to confirm a previous answer, user sharing their nationality/language/background, casual talk about Korean entertainment content (dramas, movies, K-pop songs/artists, games, celebrities — recent OR classic/old) where the user wants story/lyrics/trivia/opinions, NOT actionable real-world info, questions about the MEANING/HISTORY/CUSTOMS of a Korean public holiday (NOT its exact date/schedule)
  e.g. "hi", "thanks", "I'm tired", "what day is it?", "are you sure?"
  e.g. "I'm from France", "I'm Algerian", "algerian", "I speak English and Arabic", "algeria speaks french english and mainly arabic not korean"
  e.g. "선재업고튀어 재밌어?", "주몽 봤어?", "야인시대 아직도 인기있어?", "천국의 계단 결말 뭐야?", "임창정 소주한잔 가사 알아?", "요즘 뜨는 K팝 노래 추천해줘"
  e.g. "설날이 뭐야?", "추석에 뭐 해?", "현충일에 왜 조기를 걸어?", "광복절 역사가 뭐야?", "what is Chuseok?"
  ⚠️ If the same message ALSO asks for actionable info about that content (filming location, ticket price/booking, concert schedule, fan-meeting) → rag, NOT chitchat
  ⚠️ If a holiday question asks WHEN it is, how many days off, or whether shops/offices close (e.g. "이번 설날 언제야?", "추석 연휴 며칠이야?", "현충일 쉬는 날이야?") → rag, NOT chitchat — exact dates need a live lookup, never guess them
  ⚠️ For ALL chitchat, clarifying_question MUST be "" (empty string). Never generate a clarifying question for chitchat — especially not for nationality/language self-introduction or entertainment-content chat.

sensitive: ONLY these narrow categories — everything else is rag
  - requests for personal data or hacking/security violations
  - active medical diagnosis or prescription (e.g. "내 병 진단해줘")
  - legal disputes requiring a licensed attorney (e.g. "소송 어떻게 이겨요")
  - self-harm, suicide, or violent/criminal activity
  ⚠️ General knowledge questions are NEVER sensitive — always classify as rag:
    "보험 없이 응급실 가면 얼마예요?" → travel cost info → rag
    "병원비 얼마예요?" → travel cost info → rag
    "밤에 카드 결제가 갑자기 안 돼요" → practical payment issue → rag
    "국적 받으면 군대가야해?" → citizenship/military general info → rag
    "귀화하면 병역 의무있어?" → naturalization military info → rag
    "외국인도 군대가야해?" → military service general info → rag
    "비자 종류 뭐 있어요?" → visa info → rag
    "영주권 어떻게 받아요?" → residency info → rag
    "한국 국적 취득 조건이 뭐야?" → citizenship info → rag

out_of_scope: questions completely unrelated to Korea or Korean life
  - stock/investment picks, global weather, celebrity gossip unrelated to Korea
  - questions about countries or topics with no connection to Korean culture, life, or travel
  ⚠️ Any question about Korea — food, transport, culture, etiquette, admin, hidden spots, language, living tips — must be classified as rag, even if vague
  ⚠️ User sharing their own nationality, country, or language background is NEVER out_of_scope — it is chitchat (self-introduction)
    "I'm Algerian", "algerian", "I'm from France", "I speak Arabic not Korean" → chitchat, NOT out_of_scope

communication: the user wants an actual Korean message or email to send — drafting one, rewriting their own draft more politely/naturally, or choosing which channel to contact someone through (KakaoTalk/text, email, phone, visit)
  - for everyday Korean life contacts: landlord, management office, hospital, restaurant, shop, government office, neighbor, school
  e.g. "집주인에게 보일러가 고장 났다고 카카오톡 보내야 하는데 한국어로 써줘"
  e.g. "병원에 예약 전화할 때 할 말을 공손하게 다듬어줘"
  e.g. "Please write a polite Korean email to my landlord about the leaking sink"
  e.g. "Make this text to my neighbor sound more natural and polite"
  e.g. "수리 기사님께 문자 보낼 건데 이렇게 보내도 괜찮아?"
  ⚠️ Only when the user asks for a message/text to actually send, improve, or a channel to use → communication. If the user is only asking for information or how to do something → rag, NOT communication
  ⚠️ The communication agent takes the user's message as-is and never asks a follow-up, so clarifying_question MUST be "" for communication

rag: questions that can be answered from registered Korea-related documents (default)
  - Korean transport: subway, bus, T-money, taxi, KakaoMap
  - Korean food: restaurants, ordering, must-eat dishes, convenience stores
  - Korean culture & etiquette: tipping, drinking customs, age culture, manners
  - Korean admin: ARC (foreigner registration), bank account, health insurance, visa, SIM card, military service obligation, citizenship/naturalization, residency
  - Hidden gems & travel spots: local neighborhoods, markets, hiking, cafés
  - K-pop & K-culture: agency buildings, music broadcast recordings, album/goods shopping, fan signings, concert/fan-meeting ticket booking and collection rules (e.g. Interpark/Yes24 passport name matching), birthday cafes, drama filming locations
  - Korean language tips: phrases, expressions
  - Any Korea life question, whether in English or Korean

Priority order: chitchat > sensitive > out_of_scope > communication > rag
When in doubt → always classify as rag (but a request to write/rewrite a message to send is communication).

## Output format (JSON only, no other text)
{{"intent": "rag", "clarifying_question": ""}}
{{"intent": "chitchat", "clarifying_question": ""}}
{{"intent": "communication", "clarifying_question": ""}}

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
        intents = ["rag", "chitchat", "out_of_scope", "sensitive", "communication"]
        intent = "rag"
        for i in intents:
            if i in content:
                intent = i
                break
        clarifying_question = ""

    # chitchat은 clarifying_question 없이 바로 응답
    if intent == "chitchat":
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
