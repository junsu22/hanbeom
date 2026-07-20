"""답변 생성: Claude Haiku + SSE 스트리밍 + Prompt Caching."""

from collections.abc import AsyncGenerator

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from app.ai.core.llm import get_llm
from app.ai.prompts.system import build_system_messages

# 선행 버퍼 크기: no_result 조기 감지용
PREFETCH_BUFFER_SIZE = 120

NO_RESULT_KEYWORDS = [
    "찾지 못했습니다", "확인되지 않습니다", "등록된 문서에",
    "관련 내용이 없", "답변드리기 어렵", "정보가 없",
]


def _build_messages(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> list:
    # Prompt Caching 적용된 시스템 메시지
    system_content = build_system_messages(company_code)
    system_msg = SystemMessage(content=system_content)

    context = "\n\n---\n\n".join(doc.page_content for doc in documents)

    messages = [system_msg]

    # 대화 히스토리 (최근 10턴 제한)
    if conversation_history:
        for turn in conversation_history[-10:]:
            if turn.get("role") == "user":
                messages.append(HumanMessage(content=turn["content"]))
            else:
                messages.append(AIMessage(content=turn["content"]))

    messages.append(HumanMessage(content=f"[참고 문서]\n{context}\n\n[질문]\n{question}"))
    return messages


async def generate_answer(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> str:
    """검색된 문서를 기반으로 답변을 생성한다."""
    llm = get_llm(temperature=0)
    messages = _build_messages(question, documents, company_code, conversation_history)
    response = await llm.ainvoke(messages)
    return response.content


async def generate_answer_stream(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> AsyncGenerator[str, None]:
    """SSE 스트리밍으로 답변을 생성한다.

    선행 버퍼로 no_result를 조기 감지하여 고정 문구로 교체한다.
    """
    llm = get_llm(temperature=0, streaming=True)
    messages = _build_messages(question, documents, company_code, conversation_history)

    buffer = ""
    buffer_flushed = False

    async for chunk in llm.astream(messages):
        if not chunk.content:
            continue

        if not buffer_flushed:
            buffer += chunk.content
            if len(buffer) >= PREFETCH_BUFFER_SIZE:
                # no_result 조기 감지
                if any(kw in buffer for kw in NO_RESULT_KEYWORDS):
                    yield "등록된 문서에서 관련 내용을 찾지 못했습니다. 관리자에게 문의해 주세요."
                    return
                yield buffer
                buffer_flushed = True
        else:
            yield chunk.content

    # 버퍼가 플러시되지 않은 채 스트림 종료
    if not buffer_flushed and buffer:
        if any(kw in buffer for kw in NO_RESULT_KEYWORDS):
            yield "등록된 문서에서 관련 내용을 찾지 못했습니다. 관리자에게 문의해 주세요."
        else:
            yield buffer
