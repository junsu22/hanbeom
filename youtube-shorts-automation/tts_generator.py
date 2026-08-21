"""
tts_generator.py
OpenAI TTS API로 영어 나레이션 MP3를 생성합니다.
"""

import logging
from pathlib import Path
from typing import Optional

from config import settings

logger = logging.getLogger(__name__)


def generate_narration(text: str, output_path: Path) -> Optional[Path]:
    """
    영어 텍스트를 MP3 나레이션으로 변환합니다.

    Args:
        text: 변환할 영어 나레이션 텍스트
        output_path: 저장할 MP3 파일 경로

    Returns:
        저장된 MP3 파일 경로 또는 실패 시 None
    """
    try:
        from openai import OpenAI
    except ImportError:
        logger.error("openai가 설치되지 않았습니다. pip install openai")
        return None

    try:
        client = OpenAI(api_key=settings.openai_api_key)

        logger.info("OpenAI TTS API 호출 중...")
        response = client.audio.speech.create(
            model="tts-1",
            voice=settings.tts.voice_name,
            input=text,
            speed=settings.tts.speaking_rate,
        )

        output_path.parent.mkdir(parents=True, exist_ok=True)
        response.stream_to_file(str(output_path))

        size_kb = output_path.stat().st_size / 1024
        logger.info(f"나레이션 생성 완료: {output_path} ({size_kb:.1f} KB)")
        return output_path

    except Exception as e:
        logger.error(f"TTS 생성 실패: {e}")
        return None


def get_audio_duration(audio_path: Path) -> float:
    """
    MP3 파일의 길이(초)를 반환합니다.

    Args:
        audio_path: MP3 파일 경로

    Returns:
        오디오 길이 (초)
    """
    try:
        from moviepy import AudioFileClip
        with AudioFileClip(str(audio_path)) as audio:
            return audio.duration
    except Exception as e:
        logger.warning(f"오디오 길이 측정 실패: {e}, 기본값 45초 사용")
        return 45.0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    test_text = (
        "Did you know that in Korean convenience stores, "
        "you can actually eat ramen right inside the store? "
        "They have hot water dispensers and little tables just for this. "
        "It's completely normal here — locals do it all the time!"
    )
    output = Path("output/test_narration.mp3")
    result = generate_narration(test_text, output)
    if result:
        duration = get_audio_duration(result)
        print(f"생성 완료: {result} ({duration:.1f}초)")
