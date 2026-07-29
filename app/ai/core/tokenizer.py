"""한국어 간이 토크나이저 — BM25 색인용 정규식 기반."""

import re

_SPLIT_RE = re.compile(r"[\s\.,!?;:·\-_/\\|()「」『』【】\[\]{}<>\"']+")

# 조사 목록 — 긴 것부터 체크해야 부분 제거 방지
_KO_PARTICLES = [
    "에서도", "이에요", "으로는", "이지만", "이라는",
    "에서", "으로", "이랑", "이나", "이고", "이며", "이라", "에도", "에는", "에게", "에요", "이요",
    "는", "은", "이", "가", "을", "를", "도", "만", "의", "와", "과",
]


def _strip_particle(token: str) -> str:
    """한국어 토큰에서 조사 제거. 비한국어 토큰은 그대로."""
    if not any('가' <= c <= '힣' for c in token):
        return token
    for p in _KO_PARTICLES:
        if token.endswith(p) and len(token) - len(p) >= 2:
            return token[:-len(p)]
    return token


def tokenize(text: str) -> list[str]:
    """공백/구두점 기준 분리 후 2자 이상 토큰 반환.
    한국어 조사 제거 어근도 함께 포함해 BM25 재현율을 높인다.

    예) '치맥이 뭐예요?' → ['치맥이', '치맥', '뭐예요']
    """
    result = []
    seen: set[str] = set()
    for tok in _SPLIT_RE.split(text):
        if len(tok) < 2:
            continue
        if tok not in seen:
            result.append(tok)
            seen.add(tok)
        stem = _strip_particle(tok)
        if stem != tok and len(stem) >= 2 and stem not in seen:
            result.append(stem)
            seen.add(stem)
    return result
