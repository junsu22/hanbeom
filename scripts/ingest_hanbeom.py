"""
한범이 K-culture 콘텐츠 인덱싱 스크립트
Usage: python scripts/ingest_hanbeom.py
"""

import asyncio
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 프로젝트 루트를 path에 추가
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

CONTENT_DIR = Path(__file__).parent.parent / "data" / "content"
COMPANY_CODE = "hanbeom"

CONTENT_FILES = [
    "korea-1.txt",
    "knowledge_food_culture.txt",
    "knowledge_transport.txt",
    "knowledge_practical.txt",
    "knowledge_culture_etiquette.txt",
]


async def ingest_all():
    from app.services.ingestion import ingest_documents

    total_indexed = 0
    total_skipped = 0

    for filename in CONTENT_FILES:
        filepath = CONTENT_DIR / filename
        if not filepath.exists():
            print(f"⚠️  파일 없음: {filepath}")
            continue

        text = filepath.read_text(encoding="utf-8")
        print(f"📄 인덱싱 중: {filename} ({len(text):,} chars)")

        result = await ingest_documents(
            texts=[text],
            company_code=COMPANY_CODE,
            source_names=[filename],
        )

        indexed = result.get("indexed", 0)
        skipped = result.get("skipped", 0)
        total_indexed += indexed
        total_skipped += skipped
        print(f"   ✅ {indexed}청크 인덱싱 / {skipped}청크 스킵")

    print(f"\n🐯 완료! 총 {total_indexed}청크 인덱싱 / {total_skipped}청크 스킵")
    print(f"   company_code: {COMPANY_CODE}")


if __name__ == "__main__":
    asyncio.run(ingest_all())
