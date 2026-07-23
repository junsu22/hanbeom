"""하이브리드 검색: BM25 키워드 + 벡터 의미 검색 병렬 실행 후 점수 병합."""

import asyncio
from concurrent.futures import ThreadPoolExecutor

from langchain_core.documents import Document

from app.ai.core.tokenizer import tokenize
from app.ai.core.vectorstore import get_vectorstore, load_bm25_index
from app.ai.chains.query_processor import decompose_question, expand_synonyms

_executor = ThreadPoolExecutor(max_workers=4)


async def hybrid_search(
    query: str, company_code: str, top_k: int = 5
) -> list[Document]:
    """BM25 + 벡터 검색 결과를 RRF로 병합하여 반환한다.

    복합 질문은 자동 분리 → 서브쿼리별 병렬 검색 → dedup 병합.
    """
    sub_queries = await decompose_question(query)

    if len(sub_queries) == 1:
        return await _search_single(sub_queries[0], company_code, top_k)

    # 서브쿼리별 병렬 검색
    tasks = [_search_single(sq, company_code, top_k) for sq in sub_queries]
    all_results = await asyncio.gather(*tasks)

    # dedup 병합
    seen_hashes: set[str] = set()
    merged: list[Document] = []
    for docs in all_results:
        for doc in docs:
            h = doc.metadata.get("content_hash", doc.page_content[:100])
            if h not in seen_hashes:
                seen_hashes.add(h)
                merged.append(doc)

    return merged[:top_k]


async def _search_single(
    query: str, company_code: str, top_k: int
) -> list[Document]:
    """단일 쿼리에 대해 BM25 + 벡터 병렬 검색 후 RRF 병합."""
    expanded = expand_synonyms(query)
    loop = asyncio.get_running_loop()

    vector_task = loop.run_in_executor(
        _executor, _vector_search, query, company_code, top_k
    )
    bm25_task = loop.run_in_executor(
        _executor, _bm25_search, expanded, company_code, top_k
    )

    vector_results, bm25_results = await asyncio.gather(vector_task, bm25_task)

    return _rrf_merge(vector_results, bm25_results, top_k)


def _vector_search(
    query: str, company_code: str, top_k: int
) -> list[tuple[Document, float]]:
    """ChromaDB 벡터 유사도 검색."""
    vectorstore = get_vectorstore()
    filter_dict = {
        "$or": [
            {"company_code": {"$eq": company_code}},
            {"company_code": {"$eq": ""}},
        ]
    }
    results = vectorstore.similarity_search_with_relevance_scores(
        query, k=top_k, filter=filter_dict
    )
    return results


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
    fetched = vectorstore.get_by_ids(fetch_ids)

    score_map = {doc_id: score for doc_id, score in scored_pairs}
    results = []
    for doc in fetched:
        doc_score = score_map.get(doc.id, 0)
        results.append((doc, doc_score))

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

    for rank, (doc, _) in enumerate(vector_results):
        key = doc.metadata.get("content_hash", doc.page_content[:100])
        scores[key] = scores.get(key, 0) + 1.0 / (rrf_k + rank + 1)
        doc_map[key] = doc

    for rank, (doc, _) in enumerate(bm25_results):
        key = doc.metadata.get("content_hash", doc.page_content[:100])
        scores[key] = scores.get(key, 0) + 1.0 / (rrf_k + rank + 1)
        doc_map[key] = doc

    sorted_keys = sorted(scores, key=scores.get, reverse=True)[:top_k]
    return [doc_map[key] for key in sorted_keys]
