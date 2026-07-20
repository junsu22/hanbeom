import asyncio

from fastapi import APIRouter, Depends
from sse_starlette.sse import EventSourceResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chains.rag_chain import run_rag, run_rag_stream
from app.database import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.no_result import detect_no_result, save_no_result
from app.services.slack_notifier import notify_no_result

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """동기 답변 엔드포인트."""
    result = await run_rag(
        question=request.question,
        company_code=request.company_code,
        conversation_history=request.conversation_history,
    )

    # 미답변 감지 → DB 저장 + Slack 알림
    if detect_no_result(result["answer"]):
        await save_no_result(db, request.question, request.company_code, result["intent"])
        asyncio.create_task(notify_no_result(request.question, request.company_code))

    return ChatResponse(**result)


@router.post("/stream")
async def chat_stream(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """SSE 스트리밍 답변 엔드포인트."""

    async def generate():
        full_answer = ""
        async for chunk in run_rag_stream(
            question=request.question,
            company_code=request.company_code,
            conversation_history=request.conversation_history,
        ):
            full_answer += chunk
            yield {"data": chunk}

        # 스트리밍 완료 후 미답변 감지
        if detect_no_result(full_answer):
            await save_no_result(db, request.question, request.company_code)
            asyncio.create_task(notify_no_result(request.question, request.company_code))

    return EventSourceResponse(generate())
