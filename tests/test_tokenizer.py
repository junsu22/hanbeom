from app.ai.core.tokenizer import tokenize


def test_tokenize_korean():
    tokens = tokenize("사내 규정을 알려주세요")
    assert len(tokens) > 0
    assert all(len(t) > 1 for t in tokens)


def test_tokenize_empty():
    tokens = tokenize("")
    assert tokens == []
