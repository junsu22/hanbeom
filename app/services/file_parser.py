"""파일 형식별 텍스트 추출."""

import io
import logging

logger = logging.getLogger(__name__)


def extract_text(content: bytes, filename: str) -> str:
    """파일 바이너리에서 텍스트를 추출한다."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext in ("txt", "md"):
        try:
            return content.decode("utf-8")
        except UnicodeDecodeError:
            return content.decode("euc-kr", errors="replace")
    elif ext == "pdf":
        return _extract_pdf(content)
    elif ext in ("docx", "doc"):
        return _extract_docx(content)
    else:
        raise ValueError(f"지원하지 않는 파일 형식: .{ext}")


def _extract_pdf(content: bytes) -> str:
    """PDF에서 텍스트 추출."""
    import pymupdf

    doc = pymupdf.open(stream=content, filetype="pdf")
    pages = []
    for page in doc:
        text = page.get_text()
        if text.strip():
            pages.append(text)
    doc.close()
    return "\n\n".join(pages)


def _extract_docx(content: bytes) -> str:
    """DOCX에서 텍스트 추출."""
    from docx import Document

    doc = Document(io.BytesIO(content))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)
