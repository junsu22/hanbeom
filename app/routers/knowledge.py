import re

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.config import settings
from app.database import get_db
from app.services.file_parser import extract_text
from app.services.ingestion import ingest_documents
from app.services.no_result import get_no_results

_COMPANY_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")

router = APIRouter(
    prefix="/knowledge",
    tags=["Knowledge"],
    dependencies=[Depends(verify_api_key)],
)


def _check_company_code(code: str) -> str:
    if not _COMPANY_CODE_RE.match(code):
        raise HTTPException(400, "company_code는 영문, 숫자, -, _ 만 사용 가능 (최대 50자)")
    return code


class IngestTextRequest(BaseModel):
    texts: list[str]
    company_code: str
    source_names: list[str] | None = None

    @field_validator("company_code")
    @classmethod
    def validate_company_code(cls, v: str) -> str:
        if not _COMPANY_CODE_RE.match(v):
            raise ValueError("company_code는 영문, 숫자, -, _ 만 사용 가능 (최대 50자)")
        return v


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
    company_code = _check_company_code(company_code)

    if len(files) > settings.MAX_FILES:
        raise HTTPException(400, f"최대 {settings.MAX_FILES}개 파일만 업로드 가능합니다")

    texts = []
    names = []
    for file in files:
        content = await file.read()
        if len(content) > settings.MAX_FILE_SIZE:
            raise HTTPException(413, f"파일 '{file.filename}'이 크기 제한({settings.MAX_FILE_SIZE // 1024 // 1024}MB)을 초과합니다")
        try:
            texts.append(extract_text(content, file.filename or "unknown.txt"))
        except ValueError as e:
            raise HTTPException(400, str(e))
        except Exception as e:
            raise HTTPException(400, f"파일 '{file.filename}' 파싱 실패: {e}")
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
    if company_code:
        _check_company_code(company_code)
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
    if company_code:
        _check_company_code(company_code)
    # TODO: 군집화 연동
    return []
