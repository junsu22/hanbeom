"""
image_fetcher.py
Pexels API로 자막 세그먼트에 맞는 이미지를 검색·캐싱합니다.
"""

import hashlib
import logging
import random
from pathlib import Path
from typing import Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)

_PEXELS_URL = "https://api.pexels.com/v1/search"
_CACHE_DIR = Path(__file__).parent / "assets" / "pexels_cache"


def _cache_path(query: str) -> Path:
    key = hashlib.md5(query.lower().encode()).hexdigest()[:12]
    return _CACHE_DIR / f"{key}.jpg"


def fetch_image(query: str, fallback_query: str = "korean convenience store") -> Optional[Path]:
    """
    Pexels에서 이미지를 검색하고 로컬 캐시에 저장합니다.
    같은 쿼리는 캐시에서 즉시 반환합니다.
    """
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)

    cached = _cache_path(query)
    if cached.exists() and cached.stat().st_size > 0:
        return cached

    _HEADERS = {
        "Authorization": settings.pexels_api_key,
        "User-Agent": "Mozilla/5.0",
    }

    for q in [query, fallback_query]:
        if not q:
            continue
        # 영어만 사용 (한국어 섞이면 검색 품질 저하)
        q_clean = "".join(c for c in q if ord(c) < 128).strip()
        if not q_clean:
            continue
        try:
            resp = httpx.get(
                _PEXELS_URL,
                params={"query": q_clean, "per_page": 10, "orientation": "portrait"},
                headers=_HEADERS,
                timeout=10.0,
            )
            photos = resp.json().get("photos", [])
            if not photos:
                continue

            # 상위 3개 중 랜덤 선택 (매번 같은 사진 방지)
            top = photos[:3]
            img_url = random.choice(top)["src"]["large"]
            img_resp = httpx.get(img_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15.0, follow_redirects=True)
            cached.write_bytes(img_resp.content)
            logger.info(f"Pexels 이미지: {q_clean!r} → {cached.name}")
            return cached

        except Exception as e:
            logger.warning(f"Pexels 검색 실패 ({q_clean!r}): {e}")

    return None


def fetch_segment_images(segments, topic: str) -> list:
    """
    자막 세그먼트 목록에 대해 각각 이미지를 가져옵니다.
    image_query가 없으면 topic을 폴백으로 사용합니다.
    """
    images = []
    seen = {}  # query → path (중복 API 호출 방지)

    for seg in segments:
        query = seg.image_query or topic
        if query in seen:
            images.append(seen[query])
            continue
        img = fetch_image(query, fallback_query=f"korean convenience store {topic}")
        seen[query] = img
        images.append(img)

    return images
