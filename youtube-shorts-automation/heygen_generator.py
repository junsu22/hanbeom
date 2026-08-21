"""
heygen_generator.py
HeyGen API로 AI 아바타 영상을 생성하고 한국어 자막을 오버레이합니다.
"""

import logging
import time
from pathlib import Path
from typing import Optional

import httpx

from config import settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.heygen.com"
DEFAULT_AVATAR_ID = "Jin_expressive_2024112501"
DEFAULT_VOICE_ID = "330290724a1b470fb63153f34d4c0183"  # Annie - Lifelike (English female)


def _headers() -> dict:
    return {"X-Api-Key": settings.heygen_api_key, "Content-Type": "application/json"}


def generate_avatar_video(
    narration_text: str,
    output_path: Path,
    avatar_id: str = DEFAULT_AVATAR_ID,
    voice_id: str = DEFAULT_VOICE_ID,
    poll_interval: int = 5,
    timeout: int = 300,
) -> Optional[Path]:
    """
    HeyGen API로 AI 아바타 영상을 생성합니다.

    Args:
        narration_text: 나레이션 영어 텍스트
        output_path: 저장할 mp4 경로
        avatar_id: HeyGen 아바타 ID
        voice_id: HeyGen 음성 ID
        poll_interval: 상태 폴링 간격 (초)
        timeout: 최대 대기 시간 (초)

    Returns:
        생성된 영상 경로 또는 실패 시 None
    """
    client = httpx.Client(timeout=30)

    # 1. 영상 생성 요청
    payload = {
        "video_inputs": [
            {
                "character": {
                    "type": "avatar",
                    "avatar_id": avatar_id,
                    "avatar_style": "normal",
                },
                "voice": {
                    "type": "text",
                    "input_text": narration_text,
                    "voice_id": voice_id,
                    "speed": 0.95,
                },
                "background": {
                    "type": "color",
                    "value": "#000000",
                },
            }
        ],
        "dimension": {"width": 1080, "height": 1920},
        "caption": False,
    }

    logger.info("HeyGen 영상 생성 요청 중...")
    resp = client.post(f"{BASE_URL}/v2/video/generate", headers=_headers(), json=payload)
    resp.raise_for_status()
    result = resp.json()

    video_id = result.get("data", {}).get("video_id")
    if not video_id:
        logger.error(f"video_id 없음: {result}")
        return None
    logger.info(f"생성 시작: video_id={video_id}")

    # 2. 완료 대기 (폴링)
    elapsed = 0
    while elapsed < timeout:
        time.sleep(poll_interval)
        elapsed += poll_interval

        status_resp = client.get(
            f"{BASE_URL}/v1/video_status.get",
            headers=_headers(),
            params={"video_id": video_id},
        )
        status_resp.raise_for_status()
        status_data = status_resp.json().get("data", {})
        status = status_data.get("status", "")
        logger.info(f"상태: {status} ({elapsed}s 경과)")

        if status == "completed":
            video_url = status_data.get("video_url")
            if not video_url:
                logger.error("video_url 없음")
                return None
            break
        elif status in ("failed", "error"):
            logger.error(f"HeyGen 생성 실패: {status_data}")
            return None
    else:
        logger.error(f"타임아웃 ({timeout}s)")
        return None

    # 3. 영상 다운로드
    logger.info(f"영상 다운로드 중: {video_url}")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with client.stream("GET", video_url) as dl:
        dl.raise_for_status()
        with open(output_path, "wb") as f:
            for chunk in dl.iter_bytes(chunk_size=8192):
                f.write(chunk)

    size_mb = output_path.stat().st_size / (1024 * 1024)
    logger.info(f"HeyGen 영상 저장 완료: {output_path} ({size_mb:.1f} MB)")
    client.close()
    return output_path


def overlay_subtitles(
    video_path: Path,
    script,
    output_path: Path,
) -> Optional[Path]:
    """
    HeyGen 영상 위에 한국어/영어 자막을 오버레이합니다.
    MoviePy로 자막 타이밍을 스크립트 세그먼트 기준으로 처리합니다.
    """
    try:
        from moviepy import VideoFileClip, CompositeVideoClip, ImageClip
    except ImportError:
        logger.error("moviepy가 설치되지 않았습니다.")
        return None

    try:
        from PIL import Image, ImageDraw, ImageFont
        import numpy as np
    except ImportError:
        logger.error("PIL/numpy가 설치되지 않았습니다.")
        return None

    sub = settings.subtitle
    w, h = settings.video.width, settings.video.height

    def load_font(size):
        try:
            return ImageFont.truetype(sub.font_path, size)
        except Exception:
            return ImageFont.load_default()

    ko_font = load_font(sub.ko_fontsize)
    en_font = load_font(sub.en_fontsize)
    MARGIN = 60
    MAX_W = w - MARGIN * 2

    def wrap_text(text, font):
        dummy_img = Image.new("RGBA", (w, h))
        draw = ImageDraw.Draw(dummy_img)
        words = text.split()
        lines, cur = [], []
        for word in words:
            test = " ".join(cur + [word])
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= MAX_W:
                cur.append(word)
            else:
                if cur:
                    lines.append(" ".join(cur))
                cur = [word]
        if cur:
            lines.append(" ".join(cur))
        return lines

    def make_subtitle_overlay(ko_text, en_text):
        img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        def draw_text(text, font, color, y_ratio):
            lines = wrap_text(text, font)
            bbox_h = draw.textbbox((0, 0), "A", font=font)
            line_h = bbox_h[3] - bbox_h[1] + 8
            y_start = int(h * y_ratio)
            for i, line in enumerate(lines):
                bbox = draw.textbbox((0, 0), line, font=font)
                tw = bbox[2] - bbox[0]
                x = (w - tw) // 2
                y = y_start + i * line_h
                for dx in range(-3, 4):
                    for dy in range(-3, 4):
                        if dx != 0 or dy != 0:
                            draw.text((x + dx, y + dy), line, font=font, fill="black")
                draw.text((x, y), line, font=font, fill=color)

        if ko_text:
            draw_text(ko_text, ko_font, sub.ko_color, sub.ko_y_ratio)
        if en_text:
            draw_text(en_text, en_font, sub.en_color, sub.en_y_ratio)

        return np.array(img)

    logger.info(f"자막 오버레이 시작: {video_path}")
    base = VideoFileClip(str(video_path))
    duration = base.duration

    subtitle_clips = []
    for seg in script.subtitle_segments:
        start = seg.start
        end = min(seg.end, duration)
        if start >= duration:
            break
        frame = make_subtitle_overlay(seg.ko, seg.en)
        clip = ImageClip(frame, duration=end - start).with_start(start)
        subtitle_clips.append(clip)

    final = CompositeVideoClip([base] + subtitle_clips)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    final.write_videofile(
        str(output_path),
        fps=settings.video.fps,
        codec="libx264",
        audio_codec="aac",
        preset="fast",
        logger=None,
    )
    final.close()
    base.close()

    logger.info(f"자막 오버레이 완료: {output_path}")
    return output_path
