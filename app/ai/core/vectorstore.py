"""ChromaDB 벡터스토어 + BM25 인덱스 관리."""

import hashlib
import pickle
from functools import lru_cache
from pathlib import Path

from langchain_chroma import Chroma
from rank_bm25 import BM25Okapi

from app.ai.core.embeddings import get_embeddings
from app.config import settings

BM25_CACHE_DIR = Path(settings.CHROMA_PERSIST_DIR) / "bm25_cache"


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
    """BM25 인덱스를 디스크에 캐시."""
    BM25_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    bm25 = BM25Okapi(corpus)
    cache_path = BM25_CACHE_DIR / f"{company_code}.pkl"
    with open(cache_path, "wb") as f:
        pickle.dump({"bm25": bm25, "doc_ids": doc_ids, "corpus": corpus}, f)


def load_bm25_index(company_code: str) -> dict | None:
    """캐시된 BM25 인덱스 로드."""
    cache_path = BM25_CACHE_DIR / f"{company_code}.pkl"
    if not cache_path.exists():
        return None
    with open(cache_path, "rb") as f:
        return pickle.load(f)
