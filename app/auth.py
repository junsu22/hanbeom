"""인증 모듈 — API 키 + JWT + 비밀번호 해싱."""

import hmac
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db

_security = HTTPBearer(auto_error=False)


# ─── API Key 인증 (기존) ───────────────────────────────────────

async def verify_api_key(
    credentials: HTTPAuthorizationCredentials | None = Security(_security),
):
    """Bearer 토큰으로 API 키를 검증한다."""
    if not settings.API_KEY:
        raise HTTPException(status_code=503, detail="ADMIN_API_KEY가 설정되지 않았습니다")

    if credentials is None or not hmac.compare_digest(
        credentials.credentials, settings.API_KEY
    ):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ─── 비밀번호 해싱 ─────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ─── JWT 토큰 ──────────────────────────────────────────────────

def create_access_token(user_id: int, email: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {"sub": str(user_id), "email": email, "role": role, "exp": expire}
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다")


# ─── JWT 기반 유저 인증 ────────────────────────────────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_security),
    db: AsyncSession = Depends(get_db),
):
    """JWT 토큰으로 현재 유저를 조회한다. 인증 필수."""
    from app.models.user import User

    if credentials is None:
        raise HTTPException(status_code=401, detail="인증이 필요합니다")

    payload = decode_access_token(credentials.credentials)
    user_id = int(payload["sub"])

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=401, detail="유저를 찾을 수 없습니다")
    return user


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Security(_security),
    db: AsyncSession = Depends(get_db),
):
    """JWT 토큰이 있으면 유저를 조회, 없으면 None 반환."""
    from app.models.user import User

    if credentials is None:
        return None

    try:
        payload = decode_access_token(credentials.credentials)
    except HTTPException:
        return None

    user_id = int(payload["sub"])
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()
