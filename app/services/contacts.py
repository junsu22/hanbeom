"""회사별 담당자 연결 — 미답변/범위 밖 질문 시 적절한 담당자를 안내한다.

회사별 담당자 정보는 JSON 설정 파일에서 로드.
새 회사 온보딩 시 data/contacts/ 디렉토리에 JSON 파일 추가.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_CONTACTS_DIR = Path(__file__).parent.parent.parent / "data" / "contacts"

# 캐시: {company_code: contacts_dict}
_cache: dict[str, dict] = {}


def _load_contacts(company_code: str) -> dict:
    """회사별 담당자 설정 파일을 로드한다."""
    if company_code in _cache:
        return _cache[company_code]

    filepath = _CONTACTS_DIR / f"{company_code}.json"
    if not filepath.exists():
        # 기본 설정 시도
        filepath = _CONTACTS_DIR / "default.json"
        if not filepath.exists():
            return {}

    try:
        data = json.loads(filepath.read_text(encoding="utf-8"))
        _cache[company_code] = data
        return data
    except Exception as e:
        logger.error("담당자 설정 로드 실패 (%s): %s", company_code, e)
        return {}


def get_contacts(company_code: str) -> list[dict]:
    """회사의 전체 담당자 목록을 반환한다."""
    data = _load_contacts(company_code)
    return data.get("contacts", [])


def get_default_contact(company_code: str) -> dict | None:
    """기본 담당자(HR/총무)를 반환한다."""
    data = _load_contacts(company_code)
    default_dept = data.get("default_department", "")
    for contact in data.get("contacts", []):
        if contact.get("department") == default_dept:
            return contact
    contacts = data.get("contacts", [])
    return contacts[0] if contacts else None


def find_contact_by_keyword(company_code: str, question: str) -> dict | None:
    """질문에 매칭되는 담당자를 키워드 기반으로 찾는다."""
    for contact in get_contacts(company_code):
        keywords = contact.get("keywords", [])
        if any(kw in question for kw in keywords):
            return contact
    return None


def format_contact_for_prompt(company_code: str) -> str:
    """시스템 프롬프트에 주입할 담당자 정보 텍스트를 생성한다."""
    contacts = get_contacts(company_code)
    if not contacts:
        return ""

    lines = ["## 담당자 안내 (답변할 수 없는 질문 시 안내용)"]
    for c in contacts:
        channels = ", ".join(
            f"{ch['type']}: {ch['value']}" for ch in c.get("channels", [])
        )
        lines.append(f"- {c['department']} {c['name']} {c.get('position', '')} ({channels})")
        if c.get("keywords"):
            lines.append(f"  담당 영역: {', '.join(c['keywords'])}")
    return "\n".join(lines)


def format_contact_message(contact: dict) -> str:
    """슬랙/채팅에 표시할 담당자 안내 메시지를 생성한다."""
    if not contact:
        return ""

    name = contact.get("name", "담당자")
    dept = contact.get("department", "")
    position = contact.get("position", "")
    channels = contact.get("channels", [])

    header = f"**{dept} {name} {position}**"
    channel_lines = []
    for ch in channels:
        if ch["type"] == "SLACK":
            channel_lines.append(f"  - Slack: {ch['value']}")
        elif ch["type"] == "EMAIL":
            channel_lines.append(f"  - 이메일: {ch['value']}")
        elif ch["type"] == "PHONE":
            channel_lines.append(f"  - 전화: {ch['value']}")

    return f"\n\n📋 이 분께 문의해보세요!\n{header}\n" + "\n".join(channel_lines)
