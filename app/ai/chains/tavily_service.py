"""Tavily 실시간 웹 검색 서비스 — 트렌드/물가 질문에 사용."""

import asyncio
import os

_client = None

_TREND_KW_KO = [
    "요즘", "최근", "요새", "최신", "트렌드", "핫한", "유행", "인기있는", "인기 있는",
    "바이럴", "인스타", "틱톡", "SNS", "성심당", "2026",
    "물가", "가격이", "얼마야", "얼마예요", "얼마에요", "얼마인가요",
    "최저가", "요즘 뭐", "요즘 어디",
    "유명해", "유명한", "추천해", "추천 메뉴", "대표 메뉴", "대표 빵", "뭐 먹", "뭐가 맛있", "무슨 빵",
    "맛있는 거", "뭐 사", "뭐 살", "뭐가 유명",
]
_TREND_KW_EN = [
    "trending", "popular now", "latest", "nowadays", "these days",
    "current price", "how much does", "how much is", "tiktok", "instagram", "viral",
    "what's popular", "what is trending", "what's famous", "what's good", "recommend",
    "must try", "must eat", "best menu", "what to eat", "what to buy",
]

_EXCLUDE_KW = [
    "교통비", "지하철 요금", "버스 요금", "택시비",
]


def is_trend_question(question: str) -> bool:
    q = question.lower()
    if any(kw in q for kw in _EXCLUDE_KW):
        return False
    return any(kw in q for kw in _TREND_KW_KO + _TREND_KW_EN)


def _get_client():
    global _client
    if _client is None:
        key = os.getenv("TAVILY_API_KEY", "")
        if key:
            try:
                from tavily import TavilyClient
                _client = TavilyClient(api_key=key)
            except Exception:
                pass
    return _client


def _sync_search(query: str) -> str | None:
    client = _get_client()
    if not client:
        return None
    augmented = f"2026년 한국 {query}"
    result = client.get_search_context(
        query=augmented,
        search_depth="advanced",
        max_tokens=4000,
    )
    return result if result else None


async def search_tavily(query: str) -> str | None:
    """Tavily 검색을 비동기로 실행. 실패 시 None 반환."""
    try:
        return await asyncio.to_thread(_sync_search, query)
    except Exception:
        return None
