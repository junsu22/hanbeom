"""한국어 간이 토크나이저 — BM25 색인용 정규식 기반."""

import re

_SPLIT_RE = re.compile(r"[\s\.,!?;:·\-_/\\|()「」『』【】\[\]{}<>\"']+")


def tokenize(text: str) -> list[str]:
    """텍스트를 공백/구두점 기준으로 분리하여 2자 이상 토큰만 반환."""
    return [tok for tok in _SPLIT_RE.split(text) if len(tok) >= 2]
