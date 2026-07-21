"""메인 RAG 체인: Intent 분류 → 검색 → 생성 → 품질 검증 통합."""

from collections.abc import AsyncGenerator

from app.ai.agents.orchestrator import classify_intent
from app.ai.chains.generator import generate_answer, generate_answer_stream
from app.ai.chains.query_processor import rewrite_with_context
from app.ai.chains.retriever import hybrid_search
from app.ai.chains.verifier import self_verify, llm_judge

# Intent별 고정 응답
FIXED_RESPONSES = {
    "chitchat": "안녕하세요! 버디예요. 사내 문서에 대해 궁금한 거 있으면 편하게 물어보세요!",
    "out_of_scope": "이 질문은 제가 가진 문서 범위 밖이에요. 사내 규정이나 업무 관련 질문이면 도와드릴 수 있어요!",
    "sensitive": "이 내용은 민감한 부분이라 제가 직접 답변드리기 어려워요. 담당자분께 직접 여쭤보시는 게 정확할 거예요!",
}

NO_RESULT_MSG = "아쉽지만 이 내용은 아직 등록된 문서에 없네요. 담당자분께 여쭤보시면 정확히 알 수 있을 거예요!"


async def run_rag(
    question: str,
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> dict:
    """RAG 파이프라인 실행 (동기 응답)."""
    intent, clarifying_question = await classify_intent(question)

    if intent == "clarifying" and clarifying_question:
        return {"answer": clarifying_question, "sources": [], "intent": intent}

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

    # LLM Judge: 고위험 답변 검증
    is_safe = await llm_judge(question, answer, documents)
    if not is_safe:
        answer = "이 부분은 정확하게 답변드리려면 담당자분 확인이 필요해요. 담당 부서에 한번 여쭤보시면 좋을 것 같아요!"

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
            yield "이 부분은 정확하게 답변드리려면 담당자분 확인이 필요해요. 담당 부서에 한번 여쭤보시면 좋을 것 같아요!"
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
        yield "\n\n---\n⚠️ 위 답변이 정확하지 않을 수 있어요. 중요한 내용이라면 담당자분께 한번 더 확인해보세요!"


async def _is_high_risk(question: str) -> bool:
    """고위험 키워드가 포함된 질문인지 판별.

    도메인별로 키워드를 추가하여 사용한다.
    """
    high_risk_keywords = [
        "소송", "고소", "법적", "손해배상", "위법",
        "개인정보", "유출", "비밀번호", "보안",
    ]
    return any(kw in question for kw in high_risk_keywords)
