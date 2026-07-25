"""메인 RAG 체인: Intent 분류 → 검색 → 생성 → 품질 검증 통합."""

from collections.abc import AsyncGenerator

from app.ai.agents.communication_agent import run_communication_agent, format_communication_answer
from app.ai.agents.orchestrator import classify_intent
from app.ai.chains.chitchat import generate_chitchat
from app.ai.chains.generator import generate_answer, generate_answer_stream
from app.ai.chains.query_processor import rewrite_with_context
from app.ai.chains.retriever import hybrid_search
from app.ai.chains.messages import (
    FIXED_RESPONSES, NO_RESULT_MSG, JUDGE_UNSAFE_MSG, JUDGE_WARNING_MSG,
)
from app.ai.chains.verifier import self_verify, llm_judge


async def run_rag(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> dict:
    """RAG 파이프라인 실행 (동기 응답)."""
    intent, clarifying_question = await classify_intent(question)

    if intent == "clarifying" and clarifying_question:
        return {"answer": clarifying_question, "sources": [], "intent": intent}

    if intent == "communication":
        result = await run_communication_agent(question)
        return {"answer": format_communication_answer(result), "sources": [], "intent": intent}

    if intent == "chitchat":
        answer = await generate_chitchat(question)
        return {"answer": answer, "sources": [], "intent": intent}

    if intent in FIXED_RESPONSES:
        return {"answer": FIXED_RESPONSES[intent], "sources": [], "intent": intent}

    # 멀티턴 컨텍스트 rewrite
    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    documents = await hybrid_search(search_query, company_code)

    if not documents:
        return {"answer": NO_RESULT_MSG, "sources": [], "intent": intent}

    # Self-Verifier: 문서 관련성 판정
    is_relevant = await self_verify(question, documents)
    if not is_relevant:
        return {"answer": NO_RESULT_MSG, "sources": [], "intent": intent}

    answer = await generate_answer(
        question, documents, company_code, conversation_history
    )

    # LLM Judge: 고위험 답변만 검증
    if await _is_high_risk(question):
        is_safe = await llm_judge(question, answer, documents)
        if not is_safe:
            answer = JUDGE_UNSAFE_MSG

    sources = [
        {"content": doc.page_content[:200], "source": doc.metadata.get("source", "")}
        for doc in documents
    ]

    return {"answer": answer, "sources": sources, "intent": intent}


async def run_rag_stream(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> AsyncGenerator[str, None]:
    """RAG 파이프라인 실행 (SSE 스트리밍)."""
    intent, clarifying_question = await classify_intent(question)

    if intent == "clarifying" and clarifying_question:
        yield clarifying_question
        return

    if intent == "communication":
        result = await run_communication_agent(question)
        yield format_communication_answer(result)
        return

    if intent == "chitchat":
        answer = await generate_chitchat(question)
        yield answer
        return

    if intent in FIXED_RESPONSES:
        yield FIXED_RESPONSES[intent]
        return

    # 멀티턴 컨텍스트 rewrite
    search_query = question
    if conversation_history:
        search_query = await rewrite_with_context(question, conversation_history)

    documents = await hybrid_search(search_query, company_code)

    if not documents:
        yield NO_RESULT_MSG
        return

    # Self-Verifier
    is_relevant = await self_verify(question, documents)
    if not is_relevant:
        yield NO_RESULT_MSG
        return

    # 고위험 질문 → 스트리밍 억제 후 LLM Judge 사전 검증
    if await _is_high_risk(question):
        answer = await generate_answer(
            question, documents, company_code, conversation_history
        )
        is_safe = await llm_judge(question, answer, documents)
        if not is_safe:
            yield JUDGE_UNSAFE_MSG
        else:
            yield answer
        return

    # 일반 질문 → SSE 스트리밍 + 사후 LLM Judge 검증
    full_answer = ""
    async for chunk in generate_answer_stream(
        question, documents, company_code, conversation_history
    ):
        full_answer += chunk
        yield chunk

    # 스트리밍 완료 후 사후 검증 — 문제 발견 시 정정 메시지 전송
    is_safe = await llm_judge(question, full_answer, documents)
    if not is_safe:
        yield JUDGE_WARNING_MSG


async def _is_high_risk(question: str) -> bool:
    """고위험 키워드가 포함된 질문인지 판별.

    도메인별로 키워드를 추가하여 사용한다.
    """
    high_risk_keywords = [
        "소송", "고소", "법적", "손해배상", "위법",
        "개인정보", "유출", "비밀번호", "보안",
    ]
    return any(kw in question for kw in high_risk_keywords)
