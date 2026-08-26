"""
인천공항 교통 섹션만 hanbeom.kr 서버에 직접 인덱싱.
Usage: python scripts/ingest_airport_transport.py
"""
import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv
import os

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")

import httpx

BASE_URL = "https://hanbeom.kr"
COMPANY_CODE = "hanbeom"
CONTENT_FILE = ROOT / "data" / "content" / "knowledge_transport.txt"

# 공항 교통 섹션만 추출 (헤더 기준)
SECTION_HEADER = "## Getting from Incheon Airport to Seoul"


def extract_airport_section(text: str) -> str:
    idx = text.find(SECTION_HEADER)
    if idx == -1:
        raise ValueError(f"섹션을 찾을 수 없음: {SECTION_HEADER}")
    return text[idx:]


async def main():
    api_key = os.getenv("API_KEY")
    if not api_key:
        print("❌ API_KEY 환경변수 없음 — .env 확인 필요")
        return

    text = CONTENT_FILE.read_text(encoding="utf-8")
    section = extract_airport_section(text)
    print(f"추출된 섹션: {len(section)} chars")
    print(f"미리보기: {section[:120]}...\n")

    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "texts": [section],
        "company_code": COMPANY_CODE,
        "source_names": ["knowledge_transport_airport"],
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(f"{BASE_URL}/knowledge/ingest", json=payload, headers=headers)

    if resp.status_code == 200:
        result = resp.json()
        print(f"✅ 인덱싱 완료: {result}")
    else:
        print(f"❌ 오류 {resp.status_code}: {resp.text[:300]}")


if __name__ == "__main__":
    asyncio.run(main())
