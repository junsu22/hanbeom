"""Tavily 실시간 웹 검색 서비스 — 트렌드/물가 질문에 사용."""

import asyncio
import logging
import os

logger = logging.getLogger(__name__)

# 모듈 로드 시 API 키 존재 여부를 즉시 출력 (Railway 로그에서 확인 가능)
_startup_key = os.getenv("TAVILY_API_KEY", "")
print(
    f"[Tavily STARTUP] API key: {'SET ✓ (len={})'.format(len(_startup_key)) if _startup_key else '*** MISSING ✗ — Tavily will be disabled ***'}",
    flush=True,
)
del _startup_key

_client = None

_TREND_KW_KO = [
    # 시간성 트렌드
    "요즘", "최근", "요새", "최신", "트렌드", "핫한", "유행", "바이럴", "인스타", "틱톡", "SNS",
    # 가격 — 구체적 형태로만 매칭
    "물가", "최저가",
    "가격이", "가격은", "가격 얼마", "얼마예요", "얼마에요", "얼마야", "얼마죠", "얼마인가요",
    # 음식/맛집 — 구체적 구문만 (단독 '추천'·'인기' 제외)
    "맛집", "뭐 먹", "맛있",
    "추천 메뉴", "메뉴 추천", "인기 메뉴", "대표 메뉴",
    # 이동시간/거리
    "얼마나 걸", "소요시간", "차로 몇", "몇 분 걸", "걸어서 몇",
    # 브랜드명 고유 키워드
    "성심당",
]
_TREND_KW_EN = [
    "trending", "viral", "tiktok", "instagram",
    "what to eat", "must try", "must eat", "what's famous",
    "how long does it take", "how far", "travel time",
]

_EXCLUDE_KW = [
    "교통비", "지하철 요금", "버스 요금", "택시비",
    "지하철 타는", "버스 타는", "환승", "길찾기", "네비",
    "지하철 가격", "버스 가격",
]

_TAVILY_TIMEOUT = 5.5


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
            except Exception as e:
                logger.warning("Tavily 클라이언트 초기화 실패: %s", e)
        else:
            logger.debug("TAVILY_API_KEY 미설정 — Tavily 검색 비활성화")
    return _client


def _sync_search(query: str) -> str | None:
    client = _get_client()
    if not client:
        return None
    augmented = f"2026년 한국 {query}"
    result = client.get_search_context(
        query=augmented,
        search_depth="basic",
        max_tokens=3000,
    )
    return result if result else None


async def search_tavily(query: str) -> str | None:
    """Tavily 검색을 비동기로 실행. 타임아웃·실패 시 None 반환."""
    key = os.getenv("TAVILY_API_KEY", "")
    if not key:
        print(f"[Tavily SKIP] TAVILY_API_KEY 없음 — query: {query[:60]}", flush=True)
        return None
    print(f"[Tavily CALL] query: {query[:80]}", flush=True)
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_sync_search, query),
            timeout=_TAVILY_TIMEOUT,
        )
        print(
            f"[Tavily RESULT] {'OK — {} chars'.format(len(result)) if result else 'EMPTY (None returned)'}",
            flush=True,
        )
        return result
    except asyncio.TimeoutError:
        print(f"[Tavily TIMEOUT] {_TAVILY_TIMEOUT}s 초과 — query: {query[:60]}", flush=True)
        logger.warning("Tavily 검색 타임아웃 (%.1fs): %s", _TAVILY_TIMEOUT, query[:60])
        return None
    except Exception as e:
        print(f"[Tavily ERROR] {type(e).__name__}: {e}", flush=True)
        logger.warning("Tavily 검색 실패: %s", e)
        return None
