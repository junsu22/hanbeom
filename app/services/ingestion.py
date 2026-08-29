"""문서 인덱싱 서비스: 파일 → 청킹 → ChromaDB + BM25 저장."""

import logging
import re

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.ai.core.tokenizer import tokenize
from app.ai.core.vectorstore import content_hash, get_vectorstore, save_bm25_index

logger = logging.getLogger(__name__)

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=100,
    separators=["\n\n", "\n", ". ", " ", ""],
)

_DOC_ENTRY_SPLITTER = RecursiveCharacterTextSplitter(
    chunk_size=1500,
    chunk_overlap=150,
    separators=["\n\n", "\n", ". ", " ", ""],
)

_DOC_ENTRY_RE = re.compile(r"\n-{10,}\n")
_DOC_MARKER_RE = re.compile(r"\[DOC-\d+\]")


def _split_text(text: str) -> list[str]:
    """[DOC-XXX] 구획 구조 문서는 구분선(----) 기준으로 항목 단위 청킹,
    그 외 일반 문서는 문자 수 기준 청킹.

    구획 문서를 일반 청커에 그대로 넣으면 800자 경계가 [관련 질문/검색어]와
    [답변] 사이를 잘라, 질문 헤더만 남고 실제 답변이 잘린 청크가 만들어진다.
    """
    if len(_DOC_MARKER_RE.findall(text)) < 3:
        return text_splitter.split_text(text)

    chunks: list[str] = []
    for entry in _DOC_ENTRY_RE.split(text):
        entry = entry.strip()
        if not entry:
            continue
        if len(entry) > 1500:
            chunks.extend(_DOC_ENTRY_SPLITTER.split_text(entry))
        else:
            chunks.append(entry)
    return chunks


async def ingest_documents(
    texts: list[str],
    company_code: str,
    source_names: list[str] | None = None,
) -> dict:
    """텍스트 목록을 청킹하여 벡터 DB + BM25에 인덱싱한다.

    Returns:
        {"indexed": 신규 청크 수, "skipped": 중복 스킵 수}
    """
    vectorstore = get_vectorstore()

    all_chunks: list[Document] = []
    for i, text in enumerate(texts):
        source = source_names[i] if source_names and i < len(source_names) else f"doc_{i}"
        chunks = _split_text(text)
        for chunk in chunks:
            all_chunks.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "company_code": company_code,
                        "source": source,
                        "content_hash": content_hash(chunk),
                    },
                )
            )

    # 중복 감지: content_hash 기준
    existing_hashes: set[str] = set()
    try:
        results = vectorstore.get(where={"company_code": company_code})
        if results and results.get("metadatas"):
            existing_hashes = {
                m.get("content_hash") for m in results["metadatas"] if m
            }
    except Exception as e:
        logger.warning("중복 감지 실패 (company=%s): %s", company_code, e)

    new_chunks = [
        c for c in all_chunks if c.metadata["content_hash"] not in existing_hashes
    ]
    skipped = len(all_chunks) - len(new_chunks)

    if new_chunks:
        vectorstore.add_documents(new_chunks)

    # BM25 인덱스 재구축
    _rebuild_bm25(company_code, vectorstore)

    return {"indexed": len(new_chunks), "skipped": skipped}


def _rebuild_bm25(company_code: str, vectorstore):
    """해당 company_code의 전체 문서로 BM25 인덱스를 재구축한다."""
    try:
        results = vectorstore.get(where={"company_code": company_code})
    except Exception as e:
        logger.error("BM25 인덱스 재구축 실패 (company=%s): %s", company_code, e)
        return

    if not results or not results.get("documents"):
        return

    corpus = [tokenize(doc) for doc in results["documents"]]
    doc_ids = results["ids"]
    save_bm25_index(company_code, corpus, doc_ids)
