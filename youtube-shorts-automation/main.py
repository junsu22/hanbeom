"""
main.py
YouTube Shorts 자동화 파이프라인 — 엔트리포인트 & 스케줄러

실행 방법:
  python main.py            # 스케줄러 모드 (매일 자동 실행)
  python main.py --once     # 즉시 1회 실행 (기본 3개)
  python main.py --once --count 5  # 즉시 5개 실행
  python main.py --test     # 스크립트 생성만 테스트 (영상 생성 X)
"""

import argparse
import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import schedule
import time

from config import settings

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            settings.output_dir / "pipeline.log" if settings.output_dir.exists()
            else "pipeline.log",
            encoding="utf-8",
        ),
    ],
)
logger = logging.getLogger("main")


# ──────────────────────────────────────────────
# 토픽 트래커 (topics_used.json)
# ──────────────────────────────────────────────

def load_used_topics() -> list[str]:
    """사용된 주제 목록을 로드합니다."""
    if settings.topics_file.exists():
        with open(settings.topics_file, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_used_topic(topic: str) -> None:
    """사용된 주제를 저장합니다."""
    settings.topics_file.parent.mkdir(parents=True, exist_ok=True)
    topics = load_used_topics()
    if topic not in topics:
        topics.append(topic)
    with open(settings.topics_file, "w", encoding="utf-8") as f:
        json.dump(topics, f, ensure_ascii=False, indent=2)
    logger.info(f"주제 저장됨: {topic} (총 {len(topics)}개)")


# ──────────────────────────────────────────────
# 파이프라인 단계
# ──────────────────────────────────────────────

def _step1_generate_script(excluded_topics: list[str]):
    """Step 1: Claude API로 스크립트 생성"""
    from script_generator import generate_script
    logger.info("── Step 1: 스크립트 생성 ──")
    script = generate_script(excluded_topics)
    if not script:
        raise RuntimeError("스크립트 생성 실패")
    logger.info(f"주제: {script.topic} | 제목: {script.title_en}")
    return script


def _step2_heygen_video(script, output_dir: Path) -> Path:
    """Step 2: HeyGen AI 아바타 영상 생성"""
    from heygen_generator import generate_avatar_video, overlay_subtitles
    logger.info("── Step 2: HeyGen 아바타 영상 생성 ──")

    raw_path = output_dir / "heygen_raw.mp4"
    result = generate_avatar_video(script.narration_en, raw_path)
    if not result:
        raise RuntimeError("HeyGen 영상 생성 실패")

    logger.info("── Step 2.5: 자막 오버레이 ──")
    final_path = output_dir / "final.mp4"
    result = overlay_subtitles(raw_path, script, final_path)
    if not result:
        raise RuntimeError("자막 오버레이 실패")
    return result


def _step4_upload_youtube(script, video_path: Path) -> str:
    """Step 4: YouTube 업로드"""
    from youtube_uploader import upload_video
    logger.info("── Step 4: YouTube 업로드 ──")

    secrets_path = Path(settings.youtube_client_secrets)
    if not secrets_path.exists():
        logger.warning(f"client_secrets.json 없음 ({secrets_path}) — 업로드 건너뜀")
        return "UPLOAD_SKIPPED"

    video_id = upload_video(
        video_path=video_path,
        title=script.title_en,
        description=script.description,
        tags=script.tags,
        privacy="public",
    )
    if video_id:
        return video_id

    raise RuntimeError("YouTube 업로드 실패")


def _save_script_json(script, output_dir: Path) -> None:
    """스크립트를 JSON으로 저장합니다 (디버깅 용도)."""
    script_data = {
        "topic": script.topic,
        "topic_slug": script.topic_slug,
        "title_en": script.title_en,
        "narration_en": script.narration_en,
        "subtitle_segments": [
            {"start": s.start, "end": s.end, "ko": s.ko, "en": s.en}
            for s in script.subtitle_segments
        ],
        "description": script.description,
        "tags": script.tags,
        "category_bg": script.category_bg,
    }
    path = output_dir / "script.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(script_data, f, ensure_ascii=False, indent=2)
    logger.info(f"스크립트 저장: {path}")


# ──────────────────────────────────────────────
# 메인 파이프라인
# ──────────────────────────────────────────────

def run_pipeline(count: int = None) -> dict:
    """
    쇼츠 생성 파이프라인을 실행합니다.

    Args:
        count: 생성할 쇼츠 수 (None이면 settings.shorts_per_day 사용)

    Returns:
        실행 결과 요약 dict
    """
    count = count or settings.shorts_per_day
    used_topics = load_used_topics()
    results = {"success": [], "failed": [], "total": count}

    logger.info(f"{'='*50}")
    logger.info(f"파이프라인 시작: {count}개 쇼츠 생성")
    logger.info(f"제외 주제: {len(used_topics)}개")
    logger.info(f"{'='*50}")

    for i in range(count):
        logger.info(f"\n[{i+1}/{count}] 쇼츠 생성 시작")
        slug = "unknown"

        try:
            # Step 1: 스크립트
            script = _step1_generate_script(used_topics)
            slug = script.topic_slug

            # 출력 디렉터리 생성
            today = datetime.now().strftime("%Y-%m-%d")
            output_dir = settings.output_dir / f"{today}_{slug}"
            output_dir.mkdir(parents=True, exist_ok=True)

            # 스크립트 저장
            _save_script_json(script, output_dir)

            # Step 2: HeyGen 아바타 영상 + 자막
            video_path = _step2_heygen_video(script, output_dir)

            # Step 4: 업로드
            video_id = _step4_upload_youtube(script, video_path)

            # 주제 저장 (중복 방지)
            save_used_topic(script.topic)
            used_topics.append(script.topic)

            results["success"].append({
                "topic": script.topic,
                "video_path": str(video_path),
                "video_id": video_id,
            })
            logger.info(f"[{i+1}/{count}] 완료: {script.topic}")

        except Exception as e:
            logger.error(f"[{i+1}/{count}] 실패 (slug={slug}): {e}", exc_info=True)
            results["failed"].append({"slug": slug, "error": str(e)})

    # 결과 요약
    logger.info(f"\n{'='*50}")
    logger.info(f"파이프라인 완료: 성공 {len(results['success'])}개 / 실패 {len(results['failed'])}개")
    for item in results["success"]:
        logger.info(f"  ✓ {item['topic']} → {item['video_path']}")
    for item in results["failed"]:
        logger.info(f"  ✗ {item['slug']}: {item['error']}")
    logger.info(f"{'='*50}\n")

    return results


# ──────────────────────────────────────────────
# 테스트 모드
# ──────────────────────────────────────────────

def run_test() -> None:
    """스크립트 생성만 테스트합니다 (API 호출 없음)."""
    logger.info("테스트 모드: 스크립트 생성만 실행합니다")
    used = load_used_topics()
    from script_generator import generate_script
    script = generate_script(used)
    if script:
        print(f"\n주제: {script.topic}")
        print(f"슬러그: {script.topic_slug}")
        print(f"제목: {script.title_en}")
        print(f"나레이션 ({len(script.narration_en.split())} words):\n{script.narration_en}")
        print(f"\n자막 세그먼트 ({len(script.subtitle_segments)}개):")
        for s in script.subtitle_segments:
            print(f"  {s.start:.1f}s~{s.end:.1f}s | KO: {s.ko}")
            print(f"  {s.start:.1f}s~{s.end:.1f}s | EN: {s.en}")
        print(f"\n태그: {', '.join(script.tags)}")
    else:
        print("스크립트 생성 실패")


# ──────────────────────────────────────────────
# 스케줄러
# ──────────────────────────────────────────────

def scheduled_run() -> None:
    """스케줄러에서 호출되는 함수."""
    logger.info(f"스케줄 실행: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    run_pipeline()


def start_scheduler() -> None:
    """매일 지정 시간에 파이프라인을 실행하는 스케줄러를 시작합니다."""
    schedule_time = settings.schedule_time_utc
    schedule.every().day.at(schedule_time).do(scheduled_run)
    logger.info(f"스케줄러 시작: 매일 UTC {schedule_time}에 {settings.shorts_per_day}개 생성")
    logger.info("Ctrl+C로 종료합니다.")

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("스케줄러 종료")


# ──────────────────────────────────────────────
# CLI 진입점
# ──────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="HanBeom YouTube Shorts 자동화 파이프라인",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="스케줄러 없이 즉시 1회 실행",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=None,
        help=f"생성할 쇼츠 수 (기본값: {settings.shorts_per_day})",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="스크립트 생성만 테스트 (TTS/영상/업로드 제외)",
    )

    args = parser.parse_args()

    # output 폴더 생성
    settings.output_dir.mkdir(parents=True, exist_ok=True)

    if args.test:
        run_test()
    elif args.once:
        run_pipeline(count=args.count)
    else:
        start_scheduler()
