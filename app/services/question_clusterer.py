"""미답변 질문 의미 군집화 — Greedy cosine similarity 기반.

v1의 SCRUM-551 패턴을 v2 async/DB 구조에 맞게 재구현.
임베딩은 기존 Gemini Embedding을 재사용.
"""

import logging

import numpy as np
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.core.embeddings import get_embeddings
from app.database import async_session
from app.models.no_result import NoResultQuestion

logger = logging.getLogger(__name__)

_DEFAULT_THRESHOLD = 0.82


def _cosine_sim(a: list[float], b: list[float]) -> float:
    a_arr = np.array(a, dtype=np.float32)
    b_arr = np.array(b, dtype=np.float32)
    denom = np.linalg.norm(a_arr) * np.linalg.norm(b_arr)
    return float(np.dot(a_arr, b_arr) / denom) if denom > 0 else 0.0


def _greedy_cluster(
    questions: list[str], embeddings: list[list[float]], threshold: float
) -> list[list[int]]:
    """Greedy 군집화. threshold 이상이면 같은 클러스터로 묶음."""
    used = [False] * len(questions)
    clusters: list[list[int]] = []
    for i in range(len(questions)):
        if used[i]:
            continue
        cluster = [i]
        used[i] = True
        for j in range(i + 1, len(questions)):
            if not used[j] and _cosine_sim(embeddings[i], embeddings[j]) >= threshold:
                cluster.append(j)
                used[j] = True
        clusters.append(cluster)
    return clusters


async def compute_clusters(
    company_code: str,
    top_n: int = 5,
    threshold: float = _DEFAULT_THRESHOLD,
) -> list[dict]:
    """미답변 질문을 의미 기반으로 군집화한다.

    Returns:
        totalCount 내림차순 정렬된 상위 top_n 클러스터 목록.
        각 항목: {representative, totalCount, variantCount, variants}
    """
    async with async_session() as db:
        stmt = (
            select(NoResultQuestion)
            .where(NoResultQuestion.company_code == company_code)
            .order_by(NoResultQuestion.created_at.desc())
            .limit(500)
        )
        result = await db.execute(stmt)
        records = list(result.scalars().all())

    if not records:
        return []

    questions = [r.question for r in records]

    # 임베딩 생성 (배치)
    emb_model = get_embeddings()
    try:
        embeddings = emb_model.embed_documents(questions)
    except Exception as e:
        logger.error("임베딩 생성 실패: %s", e)
        return []

    # Greedy 군집화
    raw_clusters = _greedy_cluster(questions, embeddings, threshold)

    # 결과 정리
    clusters = []
    for indices in raw_clusters:
        cluster_questions = [questions[i] for i in indices]
        # 빈도 최다 질문을 대표로 선택
        freq: dict[str, int] = {}
        for q in cluster_questions:
            freq[q] = freq.get(q, 0) + 1
        representative = max(freq, key=lambda q: freq[q])
        variants = list({q for q in cluster_questions if q != representative})

        clusters.append({
            "representative": representative,
            "totalCount": len(cluster_questions),
            "variantCount": len(variants),
            "variants": variants,
        })

    clusters.sort(key=lambda c: c["totalCount"], reverse=True)
    return clusters[:top_n]


async def generate_summary(clusters: list[dict]) -> str:
    """클러스터 목록을 관리자용 리포트로 요약한다."""
    if not clusters:
        return "미답변 질문이 없습니다."

    from app.ai.core.llm import get_llm

    cluster_text = ""
    for i, c in enumerate(clusters, 1):
        cluster_text += f"\n{i}. \"{c['representative']}\" ({c['totalCount']}건)"
        if c["variants"]:
            cluster_text += f"\n   유사 질문: {', '.join(c['variants'][:3])}"

    prompt = f"""아래는 AI가 답변하지 못한 미답변 질문을 의미별로 묶은 군집입니다.
관리자가 어떤 문서를 보강해야 하는지 알 수 있도록 요약해주세요.

[미답변 질문 군집]
{cluster_text}

요약 형식:
1. 공통 주제를 1~2문장으로 요약
2. 구체적인 문서 보강 액션 2~3개 제안 (문서명 명시)
"""

    llm = get_llm(temperature=0)
    response = await llm.ainvoke([("human", prompt)])
    return response.content
