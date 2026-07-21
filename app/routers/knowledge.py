import logging
import re
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.config import settings
from app.database import get_db
from app.services.file_parser import extract_text
from app.services.ingestion import ingest_documents
from app.services.no_result import get_no_results

logger = logging.getLogger(__name__)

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
async def cluster_no_results(company_code: str = Query(...), top_n: int = Query(5)):
    """미답변 질문 의미 군집화."""
    _check_company_code(company_code)
    from app.services.question_clusterer import compute_clusters
    return await compute_clusters(company_code, top_n=top_n)


@router.get("/no-result/summary")
async def summarize_no_results(company_code: str = Query(...)):
    """미답변 질문 군집화 + AI 요약 리포트."""
    _check_company_code(company_code)
    from app.services.question_clusterer import compute_clusters, generate_summary
    clusters = await compute_clusters(company_code)
    summary = await generate_summary(clusters)
    return {"clusters": clusters, "summary": summary}


@router.get("/documents")
async def list_documents(company_code: str = Query(...)):
    """인덱싱된 문서 목록 조회."""
    company_code = _check_company_code(company_code)

    try:
        from app.ai.core.vectorstore import get_vectorstore

        vs = get_vectorstore()
        results = vs.get(where={"company_code": company_code})
    except Exception as e:
        logger.error("문서 목록 조회 실패 (company=%s): %s", company_code, e)
        raise HTTPException(500, "문서 목록 조회에 실패했습니다")

    if not results or not results.get("metadatas"):
        return []

    # source별 그룹핑
    source_map: dict[str, dict] = defaultdict(lambda: {"chunk_count": 0, "indexed_at": None})
    for meta in results["metadatas"]:
        if not meta:
            continue
        source = meta.get("source", "unknown")
        source_map[source]["chunk_count"] += 1
        # indexed_at: 메타데이터에 시간이 없으므로 None 유지

    return [
        {
            "source": source,
            "chunk_count": info["chunk_count"],
            "indexed_at": info["indexed_at"],
        }
        for source, info in sorted(source_map.items())
    ]


@router.delete("/documents")
async def delete_document(
    company_code: str = Query(...),
    source: str = Query(...),
):
    """특정 문서의 모든 청크를 ChromaDB에서 삭제."""
    company_code = _check_company_code(company_code)

    try:
        from app.ai.core.vectorstore import get_vectorstore

        vs = get_vectorstore()
        results = vs.get(
            where={"company_code": company_code},
        )
    except Exception as e:
        logger.error("문서 삭제 조회 실패 (company=%s, source=%s): %s", company_code, source, e)
        raise HTTPException(500, "문서 삭제에 실패했습니다")

    if not results or not results.get("ids"):
        raise HTTPException(404, "해당 문서를 찾을 수 없습니다")

    # source가 일치하는 청크 ID 필터링
    ids_to_delete = [
        doc_id
        for doc_id, meta in zip(results["ids"], results["metadatas"])
        if meta and meta.get("source") == source
    ]

    if not ids_to_delete:
        raise HTTPException(404, "해당 문서를 찾을 수 없습니다")

    try:
        collection = vs._collection
        collection.delete(ids=ids_to_delete)
    except Exception as e:
        logger.error("문서 삭제 실패 (company=%s, source=%s): %s", company_code, source, e)
        raise HTTPException(500, "문서 삭제에 실패했습니다")

    # BM25 인덱스 재구축
    try:
        from app.services.ingestion import _rebuild_bm25

        _rebuild_bm25(company_code, vs)
    except Exception as e:
        logger.warning("BM25 재구축 실패 (company=%s): %s", company_code, e)

    return {"deleted": len(ids_to_delete), "source": source}
