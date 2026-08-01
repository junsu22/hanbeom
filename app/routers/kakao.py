"""카카오 오픈빌더 스킬 서버 — 학원/소상공인 고객 질문에 RAG 답변."""

import asyncio
import hmac
import logging
import os

from fastapi import APIRouter, HTTPException, Request

_WEBHOOK_SECRET = os.getenv("KAKAO_WEBHOOK_SECRET", "")

from app.ai.agents.orchestrator import classify_intent
from app.ai.chains.chitchat import generate_chitchat
from app.ai.chains.generator import generate_answer
from app.ai.chains.retriever import hybrid_search
from app.ai.chains.messages import FIXED_RESPONSES, NO_RESULT_MSG, get_msg
from app.config import settings
from app.database import async_session
from app.models.chat_log import ChatLog
from app.services.contacts import find_contact_by_keyword, get_default_contact, format_contact_message
from app.services.no_result import detect_no_result, save_no_result

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/kakao", tags=["Kakao Bot"])


@router.post("/webhook")
async def kakao_webhook(request: Request, secret: str = ""):
    """카카오 오픈빌더 스킬 서버 엔드포인트."""
    if _WEBHOOK_SECRET and not hmac.compare_digest(secret, _WEBHOOK_SECRET):
        raise HTTPException(status_code=403, detail="Invalid webhook secret")
    body = await request.json()

    utterance = body["userRequest"]["utterance"]

    # 오픈빌더 스킬 파라미터로 학원별 코드 전달 가능
    company_code = (
        body.get("action", {}).get("params", {}).get("company_code")
        or settings.KAKAO_DEFAULT_COMPANY
    )

    try:
        # 카카오 5초 제한 — RAG 검색 + 인텐트 분류 병렬 실행
        documents, intent_result = await asyncio.gather(
            hybrid_search(utterance, company_code),
            classify_intent(utterance),
        )
        intent, _ = intent_result

        if intent == "chitchat":
            answer = await generate_chitchat(utterance)
        elif intent == "sensitive":
            answer = get_msg("sensitive", utterance)
        elif documents:
            # RAG 결과가 있으면 out_of_scope/communication 무시하고 RAG 우선
            intent = "rag"
            answer = await generate_answer(utterance, documents, company_code, [])
        elif intent in FIXED_RESPONSES:
            answer = get_msg(intent, utterance)
        else:
            answer = NO_RESULT_MSG

        is_no_result = detect_no_result(answer)
        if is_no_result:
            async with async_session() as db:
                await save_no_result(db, utterance, company_code)
            contact = (
                await find_contact_by_keyword(company_code, utterance)
                or await get_default_contact(company_code)
            )
            answer += format_contact_message(contact)

        try:
            async with async_session() as db:
                db.add(ChatLog(
                    question=utterance,
                    answer=answer,
                    intent=intent,
                    company_code=company_code,
                    is_no_result=is_no_result,
                ))
                await db.commit()
        except Exception as e:
            logger.error("ChatLog 저장 실패 (kakao): %s", e)

    except Exception as e:
        logger.error("카카오 봇 답변 실패: %s", e)
        answer = "죄송합니다, 일시적인 오류가 발생했습니다. 잠시 후 다시 질문해주세요."

    return {
        "version": "2.0",
        "template": {
            "outputs": [{"simpleText": {"text": answer}}]
        }
    }
