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
    korean_chars = sum(1 for c in question if '\uac00' <= c <= '\ud7a3')
    latin_chars = sum(1 for c in question if 'a' <= c.lower() <= 'z')
    cjk_chars = sum(1 for c in question if '\u4e00' <= c <= '\u9fff')  # 중국어
    jp_chars = sum(1 for c in question if '\u3040' <= c <= '\u30ff' or '\u31f0' <= c <= '\u31ff')  # 일본어
    thai_chars = sum(1 for c in question if '\u0e01' <= c <= '\u0e5b')  # 태국어
    # 베트남어·스페인어 등 라틴계는 diacritics로 감지
    vn_diacritics = sum(1 for c in question if c in 'ăắằẵặâấầẩẫậđêếềểễệôốồổỗộơớờởỡợưứừửữựýỳỷỹỵ')

    total = len(question.strip())
    if total == 0:
        return ""

    if korean_chars > 0 and korean_chars >= max(latin_chars, cjk_chars, jp_chars):
        return "IMPORTANT: 반드시 한국어로만 답변하세요."
    if jp_chars > 0:
        return "IMPORTANT: 必ず日本語のみで回答してください。Respond ENTIRELY in Japanese."
    if cjk_chars > 0:
        return "IMPORTANT: 请完全用中文回答。Respond ENTIRELY in Chinese."
    if thai_chars > 0:
        return "IMPORTANT: กรุณาตอบเป็นภาษาไทยทั้งหมด Respond ENTIRELY in Thai."
    if vn_diacritics > 0:
        return "IMPORTANT: Hãy trả lời hoàn toàn bằng tiếng Việt. Respond ENTIRELY in Vietnamese."
    if latin_chars > 0:
        # 라틴계 언어 — 시스템 프롬프트의 "respond in the same language" 룰에 위임
        return "IMPORTANT: Respond in the SAME language the user wrote in. Do NOT switch to English unless the user wrote in English."
    return ""


async def _build_messages(
    question: str,
    documents: list[Document],
    company_code: str,
    conversation_history: list[dict] | None = None,
) -> list:
    # Prompt Caching 적용된 시스템 메시지
    system_content = await build_system_messages(company_code)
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

    if "\n\n[" in question:
        lang_instruction = ""
    else:
        lang_instruction = _detect_lang_instruction(question)

    lang_block = f"{lang_instruction}\n" if lang_instruction else ""
    messages.append(HumanMessage(content=f"[참고 문서]\n{context}\n\n{lang_block}[질문]\n{question}"))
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
