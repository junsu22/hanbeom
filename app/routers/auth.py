"""회원가입 / 로그인 / 내 정보 조회."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models.company import Company
from app.models.user import User

router = APIRouter(prefix="/auth", tags=["Auth"])


# ─── Schemas ───────────────────────────────────────────────────

class SignupRequest(BaseModel):
    email: EmailStr
    password: str
    name: str
    company_code: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("비밀번호는 최소 8자 이상이어야 합니다")
        if not any(c.isdigit() for c in v):
            raise ValueError("비밀번호에 숫자가 포함되어야 합니다")
        return v


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserInfo(BaseModel):
    id: int
    email: str
    name: str
    role: str
    company_id: int
    company_code: str

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserInfo


# ─── Endpoints ─────────────────────────────────────────────────

@router.post("/signup", response_model=TokenResponse)
async def signup(body: SignupRequest, db: AsyncSession = Depends(get_db)):
    """이메일 + 비밀번호로 회원가입."""
    # 회사 확인
    result = await db.execute(select(Company).where(Company.code == body.company_code))
    company = result.scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail="존재하지 않는 회사 코드입니다")

    # 이메일 중복 확인
    result = await db.execute(select(User).where(User.email == body.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="이미 등록된 이메일입니다")

    # 유저 생성
    user = User(
        email=body.email,
        name=body.name,
        password_hash=hash_password(body.password),
        role="user",
        company_id=company.id,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=user.id, email=user.email, name=user.name,
            role=user.role, company_id=user.company_id,
            company_code=company.code,
        ),
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """이메일 + 비밀번호로 로그인."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()

    if not user or not user.password_hash or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="이메일 또는 비밀번호가 올바르지 않습니다")

    # 회사 코드 조회
    result = await db.execute(select(Company).where(Company.id == user.company_id))
    company = result.scalar_one()

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=user.id, email=user.email, name=user.name,
            role=user.role, company_id=user.company_id,
            company_code=company.code,
        ),
    )


@router.get("/me", response_model=UserInfo)
async def me(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """현재 로그인된 유저 정보 조회."""
    result = await db.execute(select(Company).where(Company.id == user.company_id))
    company = result.scalar_one()

    return UserInfo(
        id=user.id, email=user.email, name=user.name,
        role=user.role, company_id=user.company_id,
        company_code=company.code,
    )
