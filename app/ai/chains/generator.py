"""답변 생성: Claude Haiku + SSE 스트리밍 + Prompt Caching."""

from collections.abc import AsyncGenerator

from langchain_core.documents import Document
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

from app.ai.core.llm import get_llm
from app.ai.prompts.system import build_system_messages
from app.ai.chains.messages import NO_RESULT_MSG
from app.services.no_result import NO_RESULT_KEYWORDS

# 선행 버퍼 크기: no_result 조기 감지용
PREFETCH_BUFFER_SIZE = 120


def _detect_lang_instruction(question: str) -> str:
    """질문 언어를 감지하여 해당 언어로 응답하도록 지시를 반환한다."""
    from app.ai.chains.location_handler import _detect_lang

    lang = _detect_lang(question)
    _INSTRUCTIONS = {
        "ko": "IMPORTANT: 반드시 한국어로만 답변하세요.",
        "ja": "IMPORTANT: 必ず日本語のみで回答してください。Respond ENTIRELY in Japanese.",
        "zh": "IMPORTANT: 请完全用中文回答。Respond ENTIRELY in Chinese.",
        "th": "IMPORTANT: กรุณาตอบเป็นภาษาไทยทั้งหมด Respond ENTIRELY in Thai.",
        "vi": "IMPORTANT: Hãy trả lời hoàn toàn bằng tiếng Việt. Respond ENTIRELY in Vietnamese.",
        "en": "IMPORTANT: Respond ENTIRELY in English. Do NOT switch to Korean.",
    }
    return _INSTRUCTIONS.get(lang, "")


async def _build_messages(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> list:
    # Prompt Caching 적용된 시스템 메시지
    system_content = await build_system_messages(company_code)

    # 언어 지시문을 시스템 메시지에 추가 (한국어 문서 간섭 방지)
    if "\n\n[" not in question:
        lang_instruction = _detect_lang_instruction(question)
        if lang_instruction:
            system_content.append({"type": "text", "text": lang_instruction})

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

    # 비한국어 질문: assistant prefill로 언어 강제 (한국어 문서 간섭 차단)
    if "\n\n[" not in question:
        from app.ai.chains.location_handler import _detect_lang
        lang = _detect_lang(question)
        _PREFILLS = {
            "en": "Here is the information in English:\n",
            "ja": "日本語でお答えします：\n",
            "zh": "中文回答如下：\n",
            "th": "นี่คือข้อมูลเป็นภาษาไทย:\n",
            "vi": "Đây là thông tin bằng tiếng Việt:\n",
        }
        prefill = _PREFILLS.get(lang, "")
        if prefill:
            messages.append(AIMessage(content=prefill))

    return messages


async def generate_answer(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> str:
    """검색된 문서를 기반으로 답변을 생성한다."""
    llm = get_llm(temperature=0)
    messages = await _build_messages(question, documents, company_code, conversation_history)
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
    messages = await _build_messages(question, documents, company_code, conversation_history)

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
                    yield NO_RESULT_MSG
                    return
                yield buffer
                buffer_flushed = True
        else:
            yield chunk.content

    # 버퍼가 플러시되지 않은 채 스트림 종료
    if not buffer_flushed and buffer:
        if any(kw in buffer for kw in NO_RESULT_KEYWORDS):
            yield NO_RESULT_MSG
        else:
            yield buffer
