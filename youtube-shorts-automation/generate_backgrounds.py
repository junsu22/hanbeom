"""
generate_backgrounds.py
Unsplash에서 카테고리별 배경 이미지를 다운로드합니다. (API 키 불필요)

실행: python generate_backgrounds.py
"""

import logging
import time
import urllib.request
from pathlib import Path

from config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# picsum.photos seed 목록 (seed로 항상 같은 이미지 반환)
SEEDS = {
    "food":      [10, 42, 57, 83, 99],
    "drink":     [15, 76],
    "lifestyle": [20, 33],
    "payment":   [44],
    "service":   [61],
}


def generate_backgrounds():
    bg_base = settings.backgrounds_dir
    total = sum(len(v) for v in SEEDS.values())
    count = 0

    for category, seeds in SEEDS.items():
        folder = bg_base / category
        folder.mkdir(parents=True, exist_ok=True)

        for i, seed in enumerate(seeds):
            out_path = folder / f"{category}_{i+1:02d}.jpg"
            if out_path.exists():
                logger.info(f"이미 존재: {out_path.name} — 건너뜀")
                count += 1
                continue

            url = f"https://picsum.photos/seed/{seed}/1024/1024"
            logger.info(f"[{count+1}/{total}] 다운로드 중: {category}/{i+1} (seed={seed})")
            try:
                with urllib.request.urlopen(url, timeout=15) as resp:
                    out_path.write_bytes(resp.read())
                logger.info(f"저장 완료: {out_path} ({out_path.stat().st_size // 1024}KB)")
            except Exception as e:
                logger.error(f"다운로드 실패: {e}")

            count += 1
            time.sleep(0.3)

    logger.info(f"\n완료: {bg_base}")


if __name__ == "__main__":
    generate_backgrounds()
