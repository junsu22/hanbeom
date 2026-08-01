"""ChromaDB 벡터스토어 + BM25 인덱스 관리."""

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from langchain_chroma import Chroma
from rank_bm25 import BM25Okapi

from app.ai.core.embeddings import get_embeddings
from app.config import settings

BM25_CACHE_DIR = Path(settings.CHROMA_PERSIST_DIR) / "bm25_cache"

_COMPANY_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{1,50}$")

# 인메모리 BM25 캐시 — 서버 재시작 전까지 유지
_bm25_mem_cache: dict[str, dict] = {}


def validate_company_code(code: str) -> str:
    """company_code 입력 검증 — 경로 조작 방지."""
    if not _COMPANY_CODE_RE.match(code):
        raise ValueError(f"Invalid company_code: {code}")
    return code


@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    return Chroma(
        collection_name="knowledge",
        embedding_function=get_embeddings(),
        persist_directory=settings.CHROMA_PERSIST_DIR,
    )


def content_hash(text: str) -> str:
    """문서 중복 감지용 해시."""
    return hashlib.sha256(text.encode()).hexdigest()


def save_bm25_index(company_code: str, corpus: list[list[str]], doc_ids: list[str]):
    """BM25 인덱스를 JSON으로 디스크에 캐시. 인메모리 캐시도 함께 무효화."""
    company_code = validate_company_code(company_code)
    BM25_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = BM25_CACHE_DIR / f"{company_code}.json"
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump({"corpus": corpus, "doc_ids": doc_ids}, f, ensure_ascii=False)
    _bm25_mem_cache.pop(company_code, None)


def load_bm25_index(company_code: str) -> dict | None:
    """BM25 인덱스 로드 — 인메모리 캐시 우선, 없으면 디스크에서 로드 후 캐시."""
    company_code = validate_company_code(company_code)
    if company_code in _bm25_mem_cache:
        return _bm25_mem_cache[company_code]
    cache_path = BM25_CACHE_DIR / f"{company_code}.json"
    if not cache_path.exists():
        return None
    with open(cache_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    data["bm25"] = BM25Okapi(data["corpus"])
    _bm25_mem_cache[company_code] = data
    return data
