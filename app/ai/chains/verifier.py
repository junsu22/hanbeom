"""품질 검증 레이어: Self-Verifier + LLM Judge.

- Self-Verifier: 검색된 문서가 질문에 실제로 답할 수 있는지 판정.
  2회 연속 NO일 때만 no_result 처리 (오탐 방지).
- LLM Judge: 답변이 문서 내용과 모순되지 않는지 검증.
"""

from langchain_core.documents import Document

from app.ai.core.llm import get_llm

SELF_VERIFY_PROMPT = """아래 문서가 사용자 질문에 답할 수 있는 내용을 포함하는지 판정하세요.

## 질문
{question}

## 검색된 문서
{context}

## 판정 기준
- 문서에 질문에 직접 답할 수 있는 내용이 있으면 YES
- 질문과 관련은 있지만 직접 답하기에 불충분하면 NO
- 문서에 질문과 관련된 내용이 전혀 없으면 NO

YES 또는 NO만 출력하세요."""

LLM_JUDGE_PROMPT = """아래 답변이 제공된 문서의 내용만으로 뒷받침되는지 검증하세요.

## 질문
{question}

## 생성된 답변
{answer}

## 참고 문서
{context}

## 검증 항목 (하나라도 해당하면 UNSAFE)
1. 답변에 문서에 없는 사실, 수치, 날짜, 절차가 포함되어 있다
2. 답변이 문서 내용을 과장하거나 왜곡하고 있다
3. 답변이 "일반적으로", "보통" 등의 표현으로 외부 지식을 섞고 있다
4. 답변이 문서의 맥락을 벗어나 자체적으로 추론하고 있다

모든 항목을 통과하면 SAFE, 하나라도 해당하면 UNSAFE를 출력하세요.
SAFE 또는 UNSAFE만 출력하세요."""


async def self_verify(
    question: str,
    documents: list[Document],
    max_retries: int = 2,
) -> bool:
    """검색된 문서의 관련성을 판정한다.

    2회 연속 NO일 때만 False 반환 (오탐 방지).
    """
    if not documents:
        return False

    llm = get_llm(temperature=0)
    context = "\n\n---\n\n".join(doc.page_content for doc in documents)
    prompt = SELF_VERIFY_PROMPT.format(question=question, context=context)

    no_count = 0
    for _ in range(max_retries):
        response = await llm.ainvoke([("human", prompt)])
        result = response.content.strip().upper()

        if "YES" in result:
            return True
        if "NO" in result:
            no_count += 1

    # YES 응답이 한 번도 없으면 관련 없음으로 판정
    return no_count == 0


async def llm_judge(
    question: str,
    answer: str,
    documents: list[Document],
) -> bool:
    """답변을 문서 대조 검증한다.

    Returns:
        True: 안전 (SAFE), False: 위험 (UNSAFE)
    """
    llm = get_llm(temperature=0)
    context = "\n\n---\n\n".join(doc.page_content for doc in documents)
    prompt = LLM_JUDGE_PROMPT.format(
        question=question, answer=answer, context=context
    )

    response = await llm.ainvoke([("human", prompt)])
    result = response.content.strip().upper()

    return "UNSAFE" not in result
