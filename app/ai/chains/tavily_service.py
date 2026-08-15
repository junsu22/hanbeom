"""Tavily 실시간 웹 검색 서비스 — 트렌드/물가 질문에 사용."""

import asyncio
import os

_client = None

_TREND_KW_KO = [
    # 시간성 트렌드
    "요즘", "최근", "요새", "최신", "트렌드", "핫한", "유행", "바이럴", "인스타", "틱톡", "SNS", "2026",
    # 가격
    "물가", "가격", "얼마", "최저가",
    # 추천/메뉴 — 짧은 키워드로 변형에 모두 대응
    "추천", "메뉴", "인기", "유명", "대표",
    "뭐 먹", "뭐가", "뭐 사", "뭐 살", "무슨",
    "맛있", "어때", "어떠",
    # 브랜드명 고유 키워드
    "성심당",
]
_TREND_KW_EN = [
    "trending", "popular", "latest", "nowadays", "these days",
    "current price", "how much", "tiktok", "instagram", "viral",
    "recommend", "must try", "must eat", "best", "what to eat",
    "what to buy", "what's good", "what's famous", "famous for",
]

_EXCLUDE_KW = [
    "교통비", "지하철 요금", "버스 요금", "택시비",
    "지하철 타는", "버스 타는", "환승", "길찾기", "네비",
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
