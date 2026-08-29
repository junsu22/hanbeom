"""하이브리드 검색: BM25 키워드 + 벡터 의미 검색 후 점수 병합.

chromadb 1.x Rust 백엔드는 스레드 안전하지 않으므로
모든 chromadb 호출을 이벤트 루프 메인 스레드에서 동기 실행.
"""

import asyncio
import logging

from langchain_core.documents import Document

from app.ai.core.tokenizer import tokenize
from app.ai.core.vectorstore import get_vectorstore, load_bm25_index
from app.ai.chains.location_handler import _detect_lang
from app.ai.chains.query_processor import decompose_question, expand_synonyms, translate_to_ko

logger = logging.getLogger(__name__)


async def hybrid_search(
    query: str, company_code: str, top_k: int = 8, context_k: int = 5
) -> list[Document]:
    """BM25 + 벡터 검색 결과를 RRF로 병합하여 반환한다.

    top_k는 검색 후보 풀(랭킹 미스 완화용)이고, context_k는 실제 프롬프트에
    넣는 최종 문서 수(정밀도 유지용)다. 둘을 분리해 검색 범위를 넓히면서도
    LLM에 전달되는 컨텍스트는 좁게 유지한다.

    복합 질문은 자동 분리 → 서브쿼리별 순차 검색 → dedup 병합.
    """
    sub_queries = await decompose_question(query)

    if len(sub_queries) == 1:
        bm25_query = await _bm25_query_text(sub_queries[0])
        return await asyncio.to_thread(_search_single, sub_queries[0], bm25_query, company_code, top_k, context_k)

    seen_hashes: set[str] = set()
    merged: list[Document] = []
    for sq in sub_queries:
        bm25_query = await _bm25_query_text(sq)
        for doc in await asyncio.to_thread(_search_single, sq, bm25_query, company_code, top_k, context_k):
            h = doc.metadata.get("content_hash", doc.page_content[:100])
            if h not in seen_hashes:
                seen_hashes.add(h)
                merged.append(doc)

    return merged[:context_k]


async def _bm25_query_text(query: str) -> str:
    """BM25 검색용 쿼리 텍스트를 만든다.

    코퍼스가 대부분 한국어라, 비한국어 질문은 원문 토큰으로 BM25를 돌리면
    정답이 담긴 한국어 문서가 전혀 매칭되지 않는다 — 한국어 번역을 덧붙여
    원문(영어 문서 매칭용)과 번역문(한국어 문서 매칭용) 토큰을 모두 검색에 반영한다.
    """
    expanded = expand_synonyms(query)
    if _detect_lang(query) == "ko":
        return expanded
    translated = await translate_to_ko(query)
    return f"{expanded} {translated}"


def _search_single(
    query: str, bm25_query: str, company_code: str, top_k: int, context_k: int
) -> list[Document]:
    """단일 쿼리 BM25 + 벡터 검색 후 RRF 병합 (동기, 메인 스레드 실행)."""
    vector_results = _vector_search(query, company_code, top_k)
    bm25_results = _bm25_search(bm25_query, company_code, top_k)
    print(f"[DEBUG_TMP] bm25_query={bm25_query!r}")
    print(f"[DEBUG_TMP] vector_results={[(d.metadata.get('source'), round(s,3)) for d, s in vector_results]}")
    print(f"[DEBUG_TMP] bm25_results={[(d.metadata.get('source'), round(s,3)) for d, s in bm25_results]}")
    return _rrf_merge(vector_results, bm25_results, context_k)


def _vector_search(
    query: str, company_code: str, top_k: int
) -> list[tuple[Document, float]]:
    """ChromaDB 벡터 유사도 검색 (필터 없이 검색 후 Python 후처리 필터링)."""
    vectorstore = get_vectorstore()
    try:
        raw = vectorstore.similarity_search_with_relevance_scores(query, k=top_k * 4)
        results = [
            (doc, score) for doc, score in raw
            if doc.metadata.get("company_code") in (company_code, "")
        ]
        logger.info("vector search: raw=%d filtered=%d company=%s", len(raw), len(results), company_code)
        return sorted(results, key=lambda x: x[1], reverse=True)[:top_k]
    except Exception as e:
        logger.error("vector search failed: %s", e)
        return []


def _bm25_search(
    query: str, company_code: str, top_k: int
) -> list[tuple[Document, float]]:
    """BM25 키워드 검색."""
    cache = load_bm25_index(company_code)
    if cache is None:
        return []

    bm25 = cache["bm25"]
    doc_ids = cache["doc_ids"]

    tokens = tokenize(query)
    if not tokens:
        return []

    scores = bm25.get_scores(tokens)

    # 0점 이하 필터링 후 정렬
    scored_pairs = [
        (doc_id, score) for doc_id, score in zip(doc_ids, scores) if score > 0
    ]
    scored_pairs.sort(key=lambda x: x[1], reverse=True)
    scored_pairs = scored_pairs[:top_k]

    if not scored_pairs:
        return []

    # 배치 조회 (N+1 방지)
    fetch_ids = [doc_id for doc_id, _ in scored_pairs]
    vectorstore = get_vectorstore()
    try:
        fetched = vectorstore.get_by_ids(fetch_ids)
    except Exception as e:
        logger.warning("get_by_ids failed, fallback to get(): %s", e)
        raw = vectorstore.get(ids=fetch_ids)
        from langchain_core.documents import Document as _Doc
        fetched = [
            _Doc(page_content=text, metadata=meta or {}, id=doc_id)
            for doc_id, text, meta in zip(
                raw.get("ids", []),
                raw.get("documents", []),
                raw.get("metadatas", []),
            )
            if text
        ]

    score_map = {doc_id: score for doc_id, score in scored_pairs}
    results = []
    for doc in fetched:
        doc_score = score_map.get(doc.id, 0)
        results.append((doc, doc_score))

    logger.info("bm25 search: scored=%d fetched=%d", len(scored_pairs), len(results))
    return results


def _rrf_merge(
    vector_results: list[tuple[Document, float]],
    bm25_results: list[tuple[Document, float]],
    top_k: int,
    rrf_k: int = 60,
) -> list[Document]:
    """Reciprocal Rank Fusion으로 두 검색 결과를 병합한다."""
    scores: dict[str, float] = {}
    doc_map: dict[str, Document] = {}

    vec_score_map: dict[str, float] = {}
    for rank, (doc, rel_score) in enumerate(vector_results):
        key = doc.metadata.get("content_hash", doc.page_content[:100])
        scores[key] = scores.get(key, 0) + 1.0 / (rrf_k + rank + 1)
        doc_map[key] = doc
        vec_score_map[key] = max(vec_score_map.get(key, 0), rel_score)

    for rank, (doc, _) in enumerate(bm25_results):
        key = doc.metadata.get("content_hash", doc.page_content[:100])
        scores[key] = scores.get(key, 0) + 1.0 / (rrf_k + rank + 1)
        doc_map[key] = doc

    sorted_keys = sorted(scores, key=scores.get, reverse=True)[:top_k]
    results = []
    for key in sorted_keys:
        doc = doc_map[key]
        doc.metadata["_relevance_score"] = vec_score_map.get(key, 0.0)
        results.append(doc)
    return results
