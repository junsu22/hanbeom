from app.ai.chains.query_processor import expand_synonyms


def test_expand_synonyms_empty_dict():
    """동의어 사전이 비어있으면 원본 그대로 반환."""
    result = expand_synonyms("어떤 질문이든")
    assert result == "어떤 질문이든"


def test_expand_synonyms_no_match():
    result = expand_synonyms("오늘 날씨 어때?")
    assert result == "오늘 날씨 어때?"
