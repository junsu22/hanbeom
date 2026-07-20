from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.config import settings
from app.database import get_db
from app.services.ingestion import ingest_documents
from app.services.no_result import get_no_results

router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge"],
    dependencies=[Depends(verify_api_key)],
)


class IngestTextRequest(BaseModel):
    texts: list[str]
    company_code: str
    source_names: list[str] | None = None


@router.post("/ingest")
async def ingest_text(body: IngestTextRequest):
    """텍스트 목록을 직접 인덱싱."""
    result = await ingest_documents(
        texts=body.texts,
        company_code=body.company_code,
        source_names=body.source_names,
    )
    return result


@router.post("/ingest/files")
async def ingest_files(company_code: str, files: list[UploadFile]):
    """파일 업로드 → 텍스트 추출 → 인덱싱."""
    if len(files) > settings.MAX_FILES:
        raise HTTPException(400, f"최대 {settings.MAX_FILES}개 파일만 업로드 가능합니다")

    texts = []
    names = []
    for file in files:
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(413, f"파일 '{file.filename}'이 크기 제한({settings.MAX_FILE_SIZE // 1024 // 1024}MB)을 초과합니다")
        try:
            texts.append(content.decode("utf-8"))
        except UnicodeDecodeError:
            raise HTTPException(400, f"파일 '{file.filename}'은 UTF-8 텍스트가 아닙니다")
        names.append(file.filename or "unknown")

    result = await ingest_documents(
        texts=texts,
        company_code=company_code,
        source_names=names,
    )
    return result


@router.get("/no-result")
async def list_no_results(
    company_code: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    """미답변 질문 목록."""
    records = await get_no_results(db, company_code)
    return [
        {
            "id": r.id,
            "question": r.question,
            "company_code": r.company_code,
            "intent": r.intent,
            "created_at": r.created_at.isoformat(),
        }
        for r in records
    ]


@router.get("/no-result/clusters")
async def cluster_no_results(company_code: str | None = None):
    """미답변 질문 의미 군집화."""
    # TODO: 군집화 연동
    return []
