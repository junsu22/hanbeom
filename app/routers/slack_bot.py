"""슬랙 봇 이벤트 수신 — 사용자가 슬랙에서 질문하면 RAG로 답변."""

import hashlib
import hmac
import logging
import time

from fastapi import APIRouter, Request, Response

from app.ai.chains.rag_chain import run_rag
from app.config import settings
from app.database import async_session
from app.models.chat_log import ChatLog
from app.services.contacts import find_contact_by_keyword, get_default_contact, format_contact_message
from app.services.no_result import detect_no_result, save_no_result
from app.services.slack_notifier import notify_no_result

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/slack", tags=["Slack Bot"])

# 이미 처리한 이벤트 중복 방지 (Slack은 재전송할 수 있음) — LRU 방식
from collections import OrderedDict

_processed_events: OrderedDict[str, None] = OrderedDict()
_MAX_PROCESSED = 1000


def _verify_signature(request_body: bytes, timestamp: str, signature: str) -> bool:
    """Slack 요청 서명 검증."""
    if not settings.SLACK_SIGNING_SECRET:
        return False
    if abs(time.time() - int(timestamp)) > 60 * 5:
        return False
    base = f"v0:{timestamp}:{request_body.decode()}"
    expected = "v0=" + hmac.new(
        settings.SLACK_SIGNING_SECRET.encode(), base.encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/events")
async def slack_events(request: Request):
    """Slack Event Subscriptions 엔드포인트."""
    body = await request.body()
    payload = await request.json()

    # Slack URL 검증 (앱 등록 시 1회) — 서명 검증 전에 처리
    if payload.get("type") == "url_verification":
        return {"challenge": payload["challenge"]}

    timestamp = request.headers.get("X-Slack-Request-Timestamp", "0")
    signature = request.headers.get("X-Slack-Signature", "")

    if not _verify_signature(body, timestamp, signature):
        return Response(status_code=403)

    # 이벤트 처리
    event = payload.get("event", {})
    event_id = payload.get("event_id", "")

    # 중복 방지 (LRU: 오래된 것부터 제거하여 재처리 위험 방지)
    if event_id in _processed_events:
        return {"ok": True}
    _processed_events[event_id] = None
    while len(_processed_events) > _MAX_PROCESSED:
        _processed_events.popitem(last=False)

    # 봇 메시지 무시 (무한루프 방지)
    if event.get("bot_id") or event.get("subtype") == "bot_message":
        return {"ok": True}

    # app_mention 또는 DM 처리
    if event.get("type") in ("app_mention", "message"):
        await _handle_message(event)

    return {"ok": True}


async def _handle_message(event: dict):
    """슬랙 메시지를 받아 RAG 답변 후 슬랙에 회신."""
    from slack_sdk.web.async_client import AsyncWebClient

    text = event.get("text", "")
    channel = event.get("channel", "")
    thread_ts = event.get("thread_ts") or event.get("ts")

    # 멘션 태그 제거 (<@U12345> 형태)
    question = text.split(">", 1)[-1].strip() if "<@" in text else text.strip()
    if not question:
        return

    client = AsyncWebClient(token=settings.SLACK_BOT_TOKEN)

    # 회사 코드: 채널별 매핑 또는 기본값
    company_code = settings.SLACK_DEFAULT_COMPANY or "default"

    try:
        result = await run_rag(
            question=question,
            company_code=company_code,
            conversation_history=[],
        )
        answer = result["answer"]

        # 미답변 감지 + 담당자 안내
        is_no_result = detect_no_result(answer)
        if is_no_result:
            async with async_session() as db:
                await save_no_result(db, question, company_code)
            await notify_no_result(question, company_code)
            # 질문에 맞는 담당자 찾기, 없으면 기본 담당자
            contact = await find_contact_by_keyword(company_code, question) or await get_default_contact(company_code)
            answer += format_contact_message(contact)

        # ChatLog 저장
        try:
            async with async_session() as db:
                chat_log = ChatLog(
                    question=question,
                    answer=answer,
                    intent=result.get("intent", "rag"),
                    company_code=company_code,
                    is_no_result=is_no_result,
                )
                db.add(chat_log)
                await db.commit()
        except Exception as e:
            logger.error("ChatLog 저장 실패 (slack): %s", e)

        # 슬랙에 답변 전송
        await client.chat_postMessage(
            channel=channel,
            text=answer,
            thread_ts=thread_ts,
        )

    except Exception as e:
        logger.error("슬랙 봇 답변 실패: %s", e)
        await client.chat_postMessage(
            channel=channel,
            text="죄송합니다, 답변 처리 중 오류가 발생했습니다. 잠시 후 다시 시도해주세요.",
            thread_ts=thread_ts,
        )
