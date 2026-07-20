from fastapi import APIRouter, Depends, UploadFile
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.ingestion import ingest_documents
from app.services.no_result import get_no_results

router = APIRouter(prefix="/knowledge", tags=["Knowledge"])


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
    texts = []
    names = []
    for file in files:
        content = await file.read()
        texts.append(content.decode("utf-8"))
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
