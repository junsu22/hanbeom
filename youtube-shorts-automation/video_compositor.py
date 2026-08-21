"""
video_compositor.py
MoviePy로 배경 이미지 + 자막 + 오디오를 합성해 45초 쇼츠 영상을 만듭니다.
"""

import logging
import random
from pathlib import Path
from typing import Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from config import settings
from script_generator import Script, SubtitleSegment

logger = logging.getLogger(__name__)

# 배경 카테고리별 폴더 매핑
BG_CATEGORY_MAP = {
    "food": "food",
    "drink": "drink",
    "payment": "payment",
    "service": "service",
    "lifestyle": "lifestyle",
}


def _get_background_path(category: str) -> Optional[Path]:
    """카테고리에 맞는 배경 이미지를 랜덤 선택합니다."""
    bg_dir = settings.backgrounds_dir / BG_CATEGORY_MAP.get(category, "lifestyle")
    if bg_dir.exists():
        images = list(bg_dir.glob("*.jpg")) + list(bg_dir.glob("*.png"))
        if images:
            return random.choice(images)

    # 폴백: 전체 backgrounds 폴더에서 랜덤 선택
    all_images = list(settings.backgrounds_dir.glob("**/*.jpg")) + \
                 list(settings.backgrounds_dir.glob("**/*.png"))
    if all_images:
        logger.warning(f"카테고리 '{category}' 이미지 없음 — 랜덤 폴백")
        return random.choice(all_images)

    logger.warning("배경 이미지 없음 — 단색 배경 사용")
    return None


def _prepare_background_frame(bg_path: Optional[Path]) -> np.ndarray:
    """
    배경 이미지를 1080x1920으로 리사이즈 + 크롭합니다.
    이미지가 없으면 편의점 느낌의 그라데이션 배경을 생성합니다.
    """
    w, h = settings.video.width, settings.video.height

    if bg_path and bg_path.exists():
        img = Image.open(bg_path).convert("RGB")
        # 비율 유지하며 커버 방식 리사이즈
        img_ratio = img.width / img.height
        target_ratio = w / h
        if img_ratio > target_ratio:
            new_h = h
            new_w = int(h * img_ratio)
        else:
            new_w = w
            new_h = int(w / img_ratio)
        img = img.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - w) // 2
        top = (new_h - h) // 2
        img = img.crop((left, top, left + w, top + h))
    else:
        # 편의점 느낌 그라데이션 (진한 파랑-보라)
        img = Image.new("RGB", (w, h))
        draw = ImageDraw.Draw(img)
        for y in range(h):
            ratio = y / h
            r = int(10 + 30 * ratio)
            g = int(10 + 20 * ratio)
            b = int(60 + 80 * ratio)
            draw.line([(0, y), (w, y)], fill=(r, g, b))

    # 하단 반투명 오버레이 (자막 가독성)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    overlay_h = int(h * 0.45)
    draw.rectangle([(0, h - overlay_h), (w, h)], fill=(0, 0, 0, 160))
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay).convert("RGB")

    return np.array(img)


def _render_subtitle_frame(
    base_frame: np.ndarray,
    ko_text: str,
    en_text: str,
) -> np.ndarray:
    """
    베이스 프레임에 한국어 + 영어 자막을 렌더링합니다.
    PIL로 텍스트 렌더링 후 numpy 배열로 반환합니다.
    """
    img = Image.fromarray(base_frame.copy())
    draw = ImageDraw.Draw(img)
    w, h = settings.video.width, settings.video.height
    sub = settings.subtitle

    def load_font(size: int):
        try:
            return ImageFont.truetype(sub.font_path, size)
        except (IOError, OSError):
            logger.warning(f"폰트 로드 실패: {sub.font_path} — 기본 폰트 사용")
            try:
                return ImageFont.truetype("arial.ttf", size)
            except Exception:
                return ImageFont.load_default()

    ko_font = load_font(sub.ko_fontsize)
    en_font = load_font(sub.en_fontsize)

    MARGIN = 60  # 좌우 여백 (px)
    MAX_TEXT_W = w - MARGIN * 2

    def wrap_text(text, font):
        """텍스트를 MAX_TEXT_W 안에 들어오도록 줄바꿈합니다."""
        words = text.split()
        lines, current = [], []
        for word in words:
            test = " ".join(current + [word])
            bbox = draw.textbbox((0, 0), test, font=font)
            if bbox[2] - bbox[0] <= MAX_TEXT_W:
                current.append(word)
            else:
                if current:
                    lines.append(" ".join(current))
                current = [word]
        if current:
            lines.append(" ".join(current))
        return lines

    def draw_text_with_stroke(text, font, color, y_ratio, stroke_color="black", stroke_w=3):
        """텍스트를 중앙 정렬 + 줄바꿈 + 외곽선과 함께 그립니다."""
        lines = wrap_text(text, font)
        bbox_single = draw.textbbox((0, 0), "A", font=font)
        line_h = bbox_single[3] - bbox_single[1] + 8
        y_start = int(h * y_ratio)

        for i, line in enumerate(lines):
            bbox = draw.textbbox((0, 0), line, font=font)
            tw = bbox[2] - bbox[0]
            x = (w - tw) // 2
            y = y_start + i * line_h

            for dx in range(-stroke_w, stroke_w + 1):
                for dy in range(-stroke_w, stroke_w + 1):
                    if dx != 0 or dy != 0:
                        draw.text((x + dx, y + dy), line, font=font, fill=stroke_color)
            draw.text((x, y), line, font=font, fill=color)

    if ko_text:
        draw_text_with_stroke(ko_text, ko_font, sub.ko_color, sub.ko_y_ratio)
    if en_text:
        draw_text_with_stroke(en_text, en_font, sub.en_color, sub.en_y_ratio)

    return np.array(img)


def compose_video(
    script: Script,
    audio_path: Path,
    output_path: Path,
    segment_images: list = None,
) -> Optional[Path]:
    """
    스크립트 + 오디오 + 배경으로 최종 영상을 합성합니다.

    Args:
        script: 생성된 스크립트 객체
        audio_path: 나레이션 MP3 파일 경로
        output_path: 출력 MP4 파일 경로

    Returns:
        출력 파일 경로 또는 실패 시 None
    """
    try:
        from moviepy import AudioFileClip, ImageClip, CompositeVideoClip, concatenate_videoclips
    except ImportError:
        logger.error("moviepy가 설치되지 않았습니다. pip install moviepy")
        return None

    try:
        v = settings.video
        logger.info(f"영상 합성 시작: {script.topic}")

        # 오디오 길이 기준으로 영상 길이 결정 (최대 45초)
        with AudioFileClip(str(audio_path)) as audio_clip:
            audio_duration = min(audio_clip.duration, v.duration)

        # 자막 세그먼트별 ImageClip 생성
        clips = []
        segments = script.subtitle_segments

        for i, seg in enumerate(segments):
            start = seg.start
            end = min(seg.end, audio_duration)
            if start >= audio_duration:
                break
            duration = end - start
            if duration <= 0:
                continue

            # 세그먼트별 배경 이미지 선택
            seg_img = None
            if segment_images and i < len(segment_images):
                seg_img = segment_images[i]
            if seg_img is None:
                seg_img = _get_background_path(script.category_bg)

            base_frame = _prepare_background_frame(seg_img)
            frame = _render_subtitle_frame(base_frame, seg.ko, seg.en)
            clip = ImageClip(frame, duration=duration)
            clips.append(clip)

        # 자막 구간이 오디오보다 짧으면 마지막 구간 연장
        total_subtitle_duration = sum(c.duration for c in clips)
        fallback_bg = _get_background_path(script.category_bg)
        fallback_frame = _prepare_background_frame(fallback_bg)
        if total_subtitle_duration < audio_duration and clips:
            last_frame = _render_subtitle_frame(
                fallback_frame,
                segments[-1].ko if segments else "",
                segments[-1].en if segments else "",
            )
            padding_duration = audio_duration - total_subtitle_duration
            clips.append(ImageClip(last_frame, duration=padding_duration))
        elif not clips:
            clips.append(ImageClip(fallback_frame, duration=audio_duration))

        # 클립 연결 + 오디오 합성
        video = concatenate_videoclips(clips, method="compose")
        audio_clip = AudioFileClip(str(audio_path)).subclipped(0, audio_duration)
        video = video.with_audio(audio_clip)

        # 출력
        output_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info(f"영상 렌더링 중: {output_path}")
        video.write_videofile(
            str(output_path),
            fps=v.fps,
            codec="libx264",
            audio_codec="aac",
            preset="fast",
            logger=None,  # moviepy 내부 로그 억제
        )
        video.close()
        audio_clip.close()

        size_mb = output_path.stat().st_size / (1024 * 1024)
        logger.info(f"영상 생성 완료: {output_path} ({size_mb:.1f} MB)")
        return output_path

    except Exception as e:
        logger.error(f"영상 합성 실패: {e}", exc_info=True)
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    from script_generator import Script, SubtitleSegment

    # 테스트용 더미 스크립트
    test_script = Script(
        topic="편의점 라면",
        topic_slug="convenience-store-ramen",
        title_en="You Can Eat HOT Ramen INSIDE Korean 7-Eleven?!",
        narration_en="Did you know that in Korean convenience stores, you can eat ramen right inside?",
        subtitle_segments=[
            SubtitleSegment(0.0, 4.0, "한국 편의점의 비밀", "The Secret of Korean Convenience Stores"),
            SubtitleSegment(4.0, 8.0, "라면을 가게 안에서?", "Eating ramen INSIDE the store?"),
            SubtitleSegment(8.0, 12.0, "맞아요, 진짜예요!", "Yes, it's totally real!"),
        ],
        description="Korean convenience stores are next level.",
        tags=["Korea", "편의점", "Korean culture"],
        category_bg="food",
    )

    # 실제 테스트는 오디오 파일이 필요합니다
    print("테스트: script_generator + tts_generator 먼저 실행 후 사용하세요.")
    print(f"스크립트 주제: {test_script.topic}")
