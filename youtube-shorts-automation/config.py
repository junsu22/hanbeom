import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent


@dataclass
class VideoConfig:
    width: int = 1080
    height: int = 1920
    fps: int = 30
    duration: int = 45          # 쇼츠 길이 (초)
    bg_color: tuple = (18, 18, 18)  # 배경 폴백 색상 (거의 검정)


@dataclass
class SubtitleConfig:
    ko_fontsize: int = 62
    en_fontsize: int = 44
    ko_color: str = "white"
    en_color: str = "#FFD700"   # 골드 — 가독성
    stroke_color: str = "black"
    stroke_width: int = 3
    ko_y_ratio: float = 0.72    # 화면 높이 대비 한국어 자막 위치
    en_y_ratio: float = 0.80    # 영어 자막 위치
    font_path: str = str(BASE_DIR / "assets" / "fonts" / "NotoSansKR-Bold.ttf")


@dataclass
class TTSConfig:
    voice_name: str = "nova"    # OpenAI TTS 음성 (nova=여성 활기찬, onyx=남성 깊은)
    speaking_rate: float = 0.92  # 약간 느리게 (외국인 대상, 0.25~4.0)


@dataclass
class Settings:
    # API 키
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    pexels_api_key: str = field(default_factory=lambda: os.getenv("PEXELS_API_KEY", ""))
    heygen_api_key: str = field(default_factory=lambda: os.getenv("HEYGEN_API_KEY", ""))

    # YouTube
    youtube_client_secrets: str = field(
        default_factory=lambda: str(BASE_DIR / os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "client_secrets.json"))
    )
    youtube_token_file: str = field(
        default_factory=lambda: str(BASE_DIR / os.getenv("YOUTUBE_TOKEN_FILE", "token.json"))
    )

    # 실행
    shorts_per_day: int = field(default_factory=lambda: int(os.getenv("SHORTS_PER_DAY", 3)))
    schedule_time_utc: str = field(default_factory=lambda: os.getenv("SCHEDULE_TIME_UTC", "00:00"))

    # 경로
    output_dir: Path = field(default_factory=lambda: BASE_DIR / os.getenv("OUTPUT_DIR", "output"))
    backgrounds_dir: Path = field(default_factory=lambda: BASE_DIR / "assets" / "backgrounds")
    storage_dir: Path = field(default_factory=lambda: BASE_DIR / "storage")
    topics_file: Path = field(default_factory=lambda: BASE_DIR / "storage" / "topics_used.json")

    # 설정 객체
    video: VideoConfig = field(default_factory=VideoConfig)
    subtitle: SubtitleConfig = field(default_factory=SubtitleConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)

    # Claude 모델
    claude_model: str = "claude-sonnet-4-6"


# 싱글톤 인스턴스
settings = Settings()
