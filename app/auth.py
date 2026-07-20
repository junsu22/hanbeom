"""API 키 기반 인증."""

import hmac

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

_security = HTTPBearer(auto_error=False)


async def verify_api_key(
    credentials: HTTPAuthorizationCredentials | None = Security(_security),
):
    """Bearer 토큰으로 API 키를 검증한다.

    API_KEY 환경변수가 설정되지 않으면 인증을 건너뛴다 (개발 모드).
    """
    if not settings.API_KEY:
        return

    if credentials is None or not hmac.compare_digest(
        credentials.credentials, settings.API_KEY
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
