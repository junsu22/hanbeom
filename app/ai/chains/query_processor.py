"""쿼리 전처리: 복합 질문 분리, 동의어 확장, 컨텍스트 rewrite."""

import json

from app.ai.core.llm import get_llm

DECOMPOSE_PROMPT = """사용자 질문이 여러 주제를 포함하고 있으면 서브 질문으로 분리하세요.
단일 주제면 원래 질문만 반환하세요.

## 출력 형식 (JSON 배열만 출력)
["질문1", "질문2"]

## 질문
{question}"""

REWRITE_PROMPT = """이전 대화 맥락을 반영하여 후속 질문을 독립적인 질문으로 재작성하세요.
재작성된 질문만 출력하세요.

## 대화 히스토리
{history}

## 현재 질문
{question}"""

TRANSLATE_PROMPT = """다음 문장을 자연스러운 한국어로 번역하세요. 번역 결과만 출력하세요.

{text}"""

# 동의어 사전 — 회사별로 확장 가능하도록 설계
# TODO: DB 또는 설정 파일에서 회사별 동의어를 로드하는 메커니즘 구현
SYNONYMS: dict[str, list[str]] = {}


async def decompose_question(question: str) -> list[str]:
    """복합 질문을 서브 질문으로 분리한다."""
    # 간단한 질문은 바로 반환 (LLM 호출 절약)
    conjunctions = ["이랑", "랑", "그리고", "또", "및", "하고", "와", "과"]
    has_conjunction = any(c in question for c in conjunctions)

    if not has_conjunction and len(question) < 50:
        return [question]

    llm = get_llm(temperature=0)
    response = await llm.ainvoke(
        [("human", DECOMPOSE_PROMPT.format(question=question))]
    )

    content = response.content.strip()
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()

    try:
        sub_questions = json.loads(content)
        if isinstance(sub_questions, list) and len(sub_questions) > 0:
            return sub_questions
    except (json.JSONDecodeError, TypeError):
        pass

    return [question]


async def rewrite_with_context(
    question: str,
    conversation_history: list[dict],
) -> str:
    """대화 히스토리를 반영하여 후속 질문을 재작성한다."""
    if not conversation_history:
        return question

    # 최근 4턴만 사용
    recent = conversation_history[-4:]
    history_text = "\n".join(
        f"{'사용자' if t.get('role') == 'user' else 'AI'}: {t['content']}"
        for t in recent
    )

    llm = get_llm(temperature=0)
    response = await llm.ainvoke(
        [("human", REWRITE_PROMPT.format(history=history_text, question=question))]
    )

    rewritten = response.content.strip()
    return rewritten if rewritten else question


async def translate_to_ko(text: str) -> str:
    """비한국어 질문을 검색용으로 한국어 번역한다.

    코퍼스가 대부분 한국어라 BM25가 한국어 토큰만 매칭할 수 있음 — 번역 없이
    영어 등으로 질문하면 코퍼스의 정확한 한국어 문서는 BM25 점수를 전혀 못 받고,
    표면적으로만 관련된 (더 부실하거나 오래된) 다른 언어 문서가 대신 검색되는
    문제가 실측 확인됨(2026-08-30, TOUR_KPOP_010). 번역 실패 시 원문을 그대로 반환.
    """
    llm = get_llm(temperature=0)
    try:
        response = await llm.ainvoke([("human", TRANSLATE_PROMPT.format(text=text))])
        translated = response.content.strip()
        return translated if translated else text
    except Exception:
        return text


def expand_synonyms(query: str) -> str:
    """동의어를 확장하여 검색 커버리지를 높인다."""
    expanded_terms = []
    for keyword, synonyms in SYNONYMS.items():
        if keyword in query:
            expanded_terms.extend(s for s in synonyms if s != keyword and s not in query)

    if expanded_terms:
        return f"{query} {' '.join(expanded_terms)}"
    return query
