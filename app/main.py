import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import Base, async_session, engine
from app.routers import auth, chat, company, contact, dashboard, knowledge, slack_bot, user

# LangSmith 트레이싱 — 환경변수 설정 (langchain이 자동 감지)
if settings.LANGCHAIN_TRACING_V2.lower() == "true" and settings.LANGCHAIN_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    # 데모 시드 데이터
    from app.seed import seed_demo_data
    async with async_session() as db:
        await seed_demo_data(db)
    yield
    await engine.dispose()


app = FastAPI(
    title="WithBuddy AI",
    description="Multi-tenant AI Knowledge Bot",
    version="2.0.0",
    lifespan=lifespan,
)

_cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,https://frontend-five-wine-1dp79w82y8.vercel.app,https://frontend-five-wine-1dp79w82y8.vercel.app",
).split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in _cors_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(company.router)
app.include_router(user.router)
app.include_router(knowledge.router)
app.include_router(dashboard.router)
app.include_router(slack_bot.router)
app.include_router(contact.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
