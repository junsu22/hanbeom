"""Notion Q&A 자동 로깅 유틸리티.

응답 완료 후 fire-and-forget으로 Notion DB에 Q&A 기록.
NOTION_TOKEN, NOTION_QA_DB_ID 환경변수가 없으면 조용히 스킵.
"""

import asyncio
import logging
import os
from datetime import datetime, timezone

import httpx

logger = logging.getLogger(__name__)

NOTION_TOKEN = os.getenv("NOTION_TOKEN", "")
NOTION_QA_DB_ID = os.getenv("NOTION_QA_DB_ID", "3bdf3919-b1b5-81a8-b022-e0028cc71a25")

# IP → 국가 코드 매핑
_COUNTRY_CODE_MAP = {
    "JP": "일본",
    "TH": "태국",
    "CA": "캐나다",
    "CN": "중국",
    "VN": "베트남",
    "US": "미국",
}

# 언어 코드 → 국가 폴백 (IP 조회 실패 시)
_LANG_TO_COUNTRY = {
    "en": "기타",
    "ja": "일본",
    "zh": "중국",
    "th": "태국",
    "vi": "베트남",
    "ko": "기타",
    "kr": "기타",
}

_INTENT_TO_TYPE = {
    "taxi": "교통",
    "transit": "교통",
    "navigation": "교통",
    "flight_info": "교통",
    "weather": "기타",
    "chitchat": "기타",
    "out_of_scope": "기타",
    "sensitive": "기타",
    "communication": "기타",
    "rag": "기타",
}

_LANG_LABEL = {
    "en": "EN",
    "ja": "JA",
    "zh": "ZH",
    "th": "TH",
    "vi": "VI",
    "ko": "KO",
    "kr": "KO",
}


def _truncate(text: str, max_len: int = 2000) -> str:
    return text[:max_len] if len(text) > max_len else text


async def _resolve_country_by_ip(ip: str) -> str:
    """ip-api.com으로 IP → 국가 조회. 실패 시 '기타' 반환."""
    if not ip or ip in ("127.0.0.1", "::1", "localhost"):
        return "기타"
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            resp = await client.get(
                f"http://ip-api.com/json/{ip}",
                params={"fields": "countryCode"},
            )
            if resp.status_code == 200:
                code = resp.json().get("countryCode", "")
                return _COUNTRY_CODE_MAP.get(code, "기타")
    except Exception:
        pass
    return "기타"


async def _post_to_notion(
    question: str, answer: str, intent: str, lang: str, client_ip: str
) -> None:
    """Notion Q&A DB에 로우 1개 추가. 에러 발생 시 무시."""
    if not NOTION_TOKEN or not NOTION_QA_DB_ID:
        return

    country = await _resolve_country_by_ip(client_ip)
    if country == "기타":
        country = _LANG_TO_COUNTRY.get(lang, "기타")

    qa_type = _INTENT_TO_TYPE.get(intent, "기타")
    lang_label = _LANG_LABEL.get(lang, "EN")
    now_iso = datetime.now(timezone.utc).isoformat()

    payload = {
        "parent": {"database_id": NOTION_QA_DB_ID},
        "properties": {
            "질문": {
                "title": [{"text": {"content": _truncate(question, 2000)}}]
            },
            "답변": {
                "rich_text": [{"text": {"content": _truncate(answer, 2000)}}]
            },
            "유형": {"select": {"name": qa_type}},
            "국가": {"select": {"name": country}},
            "언어": {"select": {"name": lang_label}},
            "날짜": {"date": {"start": now_iso}},
            "출처": {"select": {"name": "실사용자"}},
        },
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(
                "https://api.notion.com/v1/pages",
                headers={
                    "Authorization": f"Bearer {NOTION_TOKEN}",
                    "Notion-Version": "2022-06-28",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            if resp.status_code not in (200, 201):
                logger.warning("Notion Q&A 로깅 실패: %s", resp.text[:200])
    except Exception as exc:
        logger.warning("Notion Q&A 로깅 에러: %s", exc)


def log_qa(
    question: str, answer: str, intent: str, lang: str, client_ip: str = ""
) -> None:
    """응답 흐름을 블로킹하지 않고 Notion에 Q&A 기록 (fire-and-forget)."""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_post_to_notion(question, answer, intent, lang, client_ip))
    except RuntimeError:
        pass
