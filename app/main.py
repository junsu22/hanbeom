import logging
import os
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.database import Base, async_session, engine
from app.routers import auth, billing, chat, company, contact, dashboard, feedback, knowledge, menu, slack_bot, user, kakao

logger = logging.getLogger(__name__)

# LangSmith 트레이싱 — 환경변수 설정 (langchain이 자동 감지)
if settings.LANGCHAIN_TRACING_V2.lower() == "true" and settings.LANGCHAIN_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT

_CONTENT_DIR = Path("data/content")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    from app.seed import seed_demo_data
    async with async_session() as db:
        await seed_demo_data(db)

    # ChromaDB 초기화 + content 파일 자동 인덱싱 (중복은 content_hash로 자동 스킵)
    try:
        from app.ai.core.vectorstore import get_vectorstore
        from app.services.ingestion import ingest_documents
        get_vectorstore()  # 컬렉션 초기화

        if _CONTENT_DIR.exists():
            content_files = sorted(_CONTENT_DIR.glob("*.txt"))
            texts = [f.read_text(encoding="utf-8") for f in content_files]
            names = [f.name for f in content_files]
            if texts:
                result = await ingest_documents(texts=texts, company_code="hanbeom", source_names=names)
                logger.info("콘텐츠 자동 인덱싱: %s", result)
    except Exception as e:
        logger.warning("콘텐츠 자동 인덱싱 실패: %s", e)

    # 공유 httpx 클라이언트 (TCP 커넥션풀 재사용)
    import httpx
    app.state.http_client = httpx.AsyncClient(timeout=15.0)

    yield

    await app.state.http_client.aclose()
    await engine.dispose()


app = FastAPI(
    title="한범이 AI",
    description="한국 생활 도움 AI 어시스턴트",
    version="2.0.0",
    lifespan=lifespan,
)

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(self)"
        if not request.url.path.startswith("/static"):
            response.headers["X-XSS-Protection"] = "1; mode=block"
        return response

app.add_middleware(SecurityHeadersMiddleware)

_cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,https://hanbeom.up.railway.app,https://frontend-five-wine-1dp79w82y8.vercel.app",
).split(",")
_cors_origins_final = [o.strip() for o in _cors_origins]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins_final,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(billing.router)
app.include_router(chat.router)
app.include_router(company.router)
app.include_router(user.router)
app.include_router(knowledge.router)
app.include_router(dashboard.router)
app.include_router(slack_bot.router)
app.include_router(contact.router)
app.include_router(kakao.router)
app.include_router(menu.router)
app.include_router(feedback.router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/")
async def root():
    return FileResponse("app/static/landing.html")


@app.get("/app")
async def chat_app():
    return FileResponse("app/static/index.html")


@app.get("/admin")
async def admin_page():
    return FileResponse("app/static/admin.html")


@app.get("/privacy")
async def privacy():
    return FileResponse("app/static/privacy.html")


@app.get("/terms")
async def terms():
    return FileResponse("app/static/terms.html")


app.mount("/static", StaticFiles(directory="app/static"), name="static")
