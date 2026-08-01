"""간단한 인메모리 Rate Limiter — FastAPI Dependency."""
import time
from collections import defaultdict

from fastapi import HTTPException, Request

_store: dict[str, list[float]] = defaultdict(list)


def _get_key(request: Request) -> str:
    fwd = request.headers.get("X-Forwarded-For")
    return fwd.split(",")[0].strip() if fwd else (request.client.host or "unknown")


async def rate_limit_chat(request: Request) -> None:
    """채팅 엔드포인트: 분당 30회 제한."""
    key = _get_key(request)
    now = time.time()
    times = _store[key]
    times[:] = [t for t in times if now - t < 60]
    if len(times) >= 30:
        raise HTTPException(status_code=429, detail="요청이 너무 많습니다. 잠시 후 다시 시도해주세요.")
    times.append(now)
