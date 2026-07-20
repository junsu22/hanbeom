from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import Base, engine
from app.routers import chat, company, knowledge, user


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="WithBuddy AI",
    description="Multi-tenant AI Knowledge Bot",
    version="2.0.0",
    lifespan=lifespan,
)

app.include_router(chat.router)
app.include_router(company.router)
app.include_router(user.router)
app.include_router(knowledge.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
