import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, async_session, engine
from app.routers import auth, chat, company, contact, dashboard, knowledge, menu, slack_bot, user, kakao

logger = logging.getLogger(__name__)

# LangSmith 트레이싱 — 환경변수 설정 (langchain이 자동 감지)
if settings.LANGCHAIN_TRACING_V2.lower() == "true" and settings.LANGCHAIN_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT

# 시작 시 자동 인덱싱할 데모 문서 — 필요에 따라 추가/수정
_DEMO_TEXTS = [
    "물놀이 준비물: 수영복, 수건, 선크림(SPF50 이상), 물안경, 튜브, 물놀이 장난감, 갈아입을 옷, 음료수, 간식.",
]
_DEMO_SOURCE_NAMES = ["물놀이_안내.txt"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    from app.seed import seed_demo_data
    async with async_session() as db:
        await seed_demo_data(db)

    # ChromaDB 초기화 + 데모 문서 자동 인덱싱 (중복은 content_hash로 자동 스킵)
    try:
        from app.ai.core.vectorstore import get_vectorstore
        from app.services.ingestion import ingest_documents
        get_vectorstore()  # 컬렉션 초기화
        result = await ingest_documents(
            texts=_DEMO_TEXTS,
            company_code="demo",
            source_names=_DEMO_SOURCE_NAMES,
        )
        if result.get("indexed", 0) > 0:
            logger.info("데모 문서 자동 인덱싱 완료: %s", result)
    except Exception as e:
        logger.warning("데모 자동 인덱싱 실패 (수동 인제스트 필요): %s", e)

    yield
    await engine.dispose()


app = FastAPI(
    title="한범이 AI",
    description="한국 생활 도움 AI 어시스턴트",
    version="2.0.0",
    lifespan=lifespan,
)

_cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,https://hanbeom.up.railway.app,https://frontend-five-wine-1dp79w82y8.vercel.app",
).split(",")
_cors_origins_final = [o.strip() for o in _cors_origins] + ["null"]  # allow file:// prototype
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins_final,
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
app.include_router(kakao.router)
app.include_router(menu.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root():
    return FileResponse("app/static/index.html")


app.mount("/static", StaticFiles(directory="app/static"), name="static")
