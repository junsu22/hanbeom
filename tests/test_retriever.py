"""retriever RRF 병합 테스트."""

from langchain_core.documents import Document
from app.ai.chains.retriever import _rrf_merge


def _doc(content: str, hash_val: str) -> Document:
    return Document(page_content=content, metadata={"content_hash": hash_val})


def test_rrf_merge_vector_only():
    """벡터 결과만 있을 때."""
    vector = [(_doc("A", "a"), 0.9), (_doc("B", "b"), 0.8)]
    result = _rrf_merge(vector, [], top_k=5)
    assert len(result) == 2
    assert result[0].metadata["content_hash"] == "a"


def test_rrf_merge_bm25_only():
    """BM25 결과만 있을 때."""
    bm25 = [(_doc("X", "x"), 5.0), (_doc("Y", "y"), 3.0)]
    result = _rrf_merge([], bm25, top_k=5)
    assert len(result) == 2
    assert result[0].metadata["content_hash"] == "x"


def test_rrf_merge_dedup():
    """양쪽에 동일 문서가 있으면 점수가 합산되어 상위 랭크."""
    shared = _doc("Shared", "s")
    vector_only = _doc("VectorOnly", "v")
    bm25_only = _doc("BM25Only", "b")

    vector = [(shared, 0.9), (vector_only, 0.8)]
    bm25 = [(shared, 5.0), (bm25_only, 3.0)]

    result = _rrf_merge(vector, bm25, top_k=5)
    # 양쪽에 있는 shared가 1위
    assert result[0].metadata["content_hash"] == "s"


def test_rrf_merge_respects_top_k():
    """top_k 제한이 동작하는지."""
    vector = [(_doc(f"V{i}", f"v{i}"), 0.9 - i * 0.1) for i in range(5)]
    result = _rrf_merge(vector, [], top_k=2)
    assert len(result) == 2


def test_rrf_merge_empty():
    """양쪽 모두 빈 결과."""
    result = _rrf_merge([], [], top_k=5)
    assert result == []
