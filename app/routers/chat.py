import logging
import os
from datetime import datetime, timezone, timedelta

_KST = timezone(timedelta(hours=9))

import httpx
from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.chains.rag_chain import run_rag, run_rag_stream
from app.auth import get_current_user, get_optional_user, verify_api_key
from app.database import async_session, get_db
from app.rate_limit import rate_limit_chat
from app.models.chat_log import ChatLog
from app.models.user import User
from app.routers.billing import check_chat_access
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.no_result import detect_no_result, save_no_result
from app.services.slack_notifier import notify_no_result

_KAKAO_KEY = os.getenv("KAKAO_REST_API_KEY", "")
_KAKAO_RGEO = "https://dapi.kakao.com/v2/local/geo/coord2regioncode.json"

_LANG_INSTRUCTIONS = {
    "en": "Respond entirely in English. Do not use Korean characters (한글). Write Korean food/place names in romanization only (e.g. 'gukbap' not '국밥'). Use 'won' instead of '원'.",
    "ja": "日本語のみで回答してください。韓国語の文字（ハングル）は使用しないでください。",
    "zh": "请完全用中文回答。不要使用韩文字符（한글）。",
    "th": "กรุณาตอบเป็นภาษาไทยเท่านั้น อย่าใช้ตัวอักษรเกาหลี (ฮันกึล) ราคาทั้งหมดต้องแสดงเป็นวอนเกาหลี (₩) เท่านั้น ห้ามแปลงเป็นสกุลเงินอื่น",
    "vi": "Vui lòng trả lời hoàn toàn bằng tiếng Việt. Không sử dụng ký tự tiếng Hàn (한글).",
}


def _now_kst() -> datetime:
    return datetime.now(_KST)


def _date_context(now: datetime) -> str:
    m = now.month
    season = "winter" if m in (12, 1, 2) else "spring" if m in (3, 4, 5) else "summer" if m in (6, 7, 8) else "autumn"
    return f"{now.strftime('%B %d, %Y')} ({season} in Korea)"


async def _get_location_context(lat: float, lng: float) -> str:
    now = _now_kst()
    date_str = _date_context(now)
    fallback = f"User has GPS active in Korea (coords: {lat:.4f},{lng:.4f}). Today is {date_str} KST."
    if not _KAKAO_KEY:
        return fallback
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                _KAKAO_RGEO,
                params={"x": lng, "y": lat},
                headers={"Authorization": f"KakaoAK {_KAKAO_KEY}"},
                timeout=3.0,
            )
        if resp.status_code == 200:
            docs = resp.json().get("documents", [])
            if docs:
                d = docs[0]
                city = d.get('region_1depth_name', 'Korea')
                area = f"{d.get('region_2depth_name', '')} {d.get('region_3depth_name', '')}".strip()
                time_str = now.strftime("%H:%M")
                return f"near {area}, {city} (local time {time_str} KST, today is {date_str})"
    except Exception:
        pass
    return fallback

logger = logging.getLogger(__name__)

# 사후 검증 경고 접두사 — full_answer 축적에서 제외
_JUDGE_WARNING_PREFIX = "\n\n---\n⚠️"

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    bg: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_optional_user),
    _access: None = Depends(check_chat_access),
    _rl: None = Depends(rate_limit_chat),
):
    """동기 답변 엔드포인트."""
    history = [t.model_dump() for t in request.conversation_history]
    _now = _now_kst()
    location_context = f"Today is {_date_context(_now)}, local time {_now.strftime('%H:%M')} KST (Seoul)."
    if request.lat is not None and request.lng is not None:
        location_context = await _get_location_context(request.lat, request.lng)
    question = request.question
    if request.language in _LANG_INSTRUCTIONS:
        question = f"{question}\n\n[{_LANG_INSTRUCTIONS[request.language]}]"
    result = await run_rag(
        question=question,
        company_code=request.company_code,
        conversation_history=history,
        location_context=location_context,
        lat=request.lat,
        lng=request.lng,
    )

    is_no_result = detect_no_result(result["answer"])

    if is_no_result:
        await save_no_result(
            db, request.question, request.company_code, result["intent"],
            user_id=user.id if user else None,
        )
        bg.add_task(notify_no_result, request.question, request.company_code)

    # ChatLog 저장
    try:
        chat_log = ChatLog(
            question=request.question,
            answer=result["answer"],
            intent=result.get("intent", "rag"),
            company_code=request.company_code,
            is_no_result=is_no_result,
            user_id=user.id if user else None,
        )
        db.add(chat_log)
        await db.commit()
    except Exception as e:
        await db.rollback()
        logger.error("ChatLog 저장 실패: %s", e)

    return ChatResponse(**result)


@router.post("/translate")
async def translate_text(
    request: dict,
    user: User | None = Depends(get_optional_user),
):
    """경량 번역 엔드포인트 — 시스템 프롬프트 없이 순수 번역만 수행."""
    from app.ai.core.llm import get_llm

    text = request.get("text", "").strip()
    target_lang = request.get("target_lang", "Korean")
    if not text:
        return {"translation": ""}

    llm = get_llm(temperature=0)
    prompt = (
        f"You are a translator. Translate the following text to {target_lang}. "
        f"Output ONLY the translation, nothing else. No explanations, no greetings.\n\n"
        f"{text}"
    )
    response = await llm.ainvoke([("human", prompt)])
    return {"translation": response.content.strip()}


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    user: User | None = Depends(get_optional_user),
    _access: None = Depends(check_chat_access),
    _rl: None = Depends(rate_limit_chat),
):
    """SSE 스트리밍 답변 엔드포인트."""

    history = [t.model_dump() for t in request.conversation_history]
    user_id = user.id if user else None
    _now = _now_kst()
    location_context = f"Today is {_date_context(_now)}, local time {_now.strftime('%H:%M')} KST (Seoul)."
    if request.lat is not None and request.lng is not None:
        location_context = await _get_location_context(request.lat, request.lng)

    stream_question = request.question
    if request.language in _LANG_INSTRUCTIONS:
        stream_question = f"{stream_question}\n\n[{_LANG_INSTRUCTIONS[request.language]}]"

    async def generate():
        try:
            answer_only = ""
            detected_intent = "rag"
            async for chunk in run_rag_stream(
                question=stream_question,
                company_code=request.company_code,
                conversation_history=history,
                location_context=location_context,
                lat=request.lat,
                lng=request.lng,
            ):
                # intent 메타데이터 수신
                if isinstance(chunk, dict) and "__intent__" in chunk:
                    detected_intent = chunk["__intent__"]
                    continue
                # 사후 경고 메시지는 답변 축적에서 제외 (no_result 오탐 방지)
                if not chunk.startswith(_JUDGE_WARNING_PREFIX):
                    answer_only += chunk
                yield {"data": chunk}

            # 스트리밍 완료 후 미답변 감지 — 별도 DB 세션 + Slack 알림
            is_no_result = detect_no_result(answer_only)
            if is_no_result:
                async with async_session() as db:
                    await save_no_result(db, request.question, request.company_code,
                                         user_id=user_id)
                await notify_no_result(request.question, request.company_code)

            # ChatLog 저장
            try:
                async with async_session() as db:
                    chat_log = ChatLog(
                        question=request.question,
                        answer=answer_only,
                        intent=detected_intent,
                        company_code=request.company_code,
                        is_no_result=is_no_result,
                        user_id=user_id,
                    )
                    db.add(chat_log)
                    await db.commit()
            except Exception as e:
                logger.error("ChatLog 저장 실패 (stream): %s", e)

        except Exception as e:
            logger.error("스트리밍 오류: %s", e)
            yield {"data": "[오류가 발생했습니다. 다시 시도해주세요.]"}

    return EventSourceResponse(generate())


@router.get("/history")
async def chat_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """유저별 채팅 이력 조회."""
    result = await db.execute(
        select(ChatLog)
        .where(ChatLog.user_id == user.id)
        .order_by(ChatLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    logs = result.scalars().all()
    return [
        {
            "id": log.id,
            "question": log.question,
            "answer": log.answer,
            "intent": log.intent,
            "is_no_result": log.is_no_result,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
