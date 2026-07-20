"""한국어 형태소 분석 (kiwipiepy) — BM25 색인 품질 개선."""

from functools import lru_cache

from kiwipiepy import Kiwi

# 조사, 어미 등 불용 태그
STOP_TAGS = {"JKS", "JKC", "JKG", "JKO", "JKB", "JKV", "JKQ", "JX", "JC", "EP", "EF", "EC", "ETN", "ETM", "SF", "SP", "SS", "SE", "SO", "SW"}


@lru_cache(maxsize=1)
def get_kiwi() -> Kiwi:
    return Kiwi()


def tokenize(text: str) -> list[str]:
    """텍스트를 형태소 분석하여 의미 있는 토큰만 반환."""
    kiwi = get_kiwi()
    tokens = []
    for token in kiwi.tokenize(text):
        if token.tag not in STOP_TAGS and len(token.form) > 1:
            tokens.append(token.form)
    return tokens
