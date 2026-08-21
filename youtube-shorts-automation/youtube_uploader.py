"""
youtube_uploader.py
YouTube Data API v3 — OAuth 2.0로 Shorts 영상을 업로드합니다.

첫 실행 시 브라우저 인증이 필요합니다.
이후 token.json에 자격증명이 저장되어 자동 재사용됩니다.
"""

import logging
from pathlib import Path
from typing import Optional

from config import settings

logger = logging.getLogger(__name__)

_SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
_CATEGORY_PEOPLE = "22"  # People & Blogs


def _get_credentials():
    """OAuth 2.0 자격증명을 로드하거나 새로 발급합니다."""
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request

    token_path = Path(settings.youtube_token_file)
    creds = None

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), _SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                settings.youtube_client_secrets, _SCOPES
            )
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")
        logger.info(f"토큰 저장됨: {token_path}")

    return creds


def upload_video(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str = "public",
) -> Optional[str]:
    """
    YouTube에 Shorts 영상을 업로드합니다.

    Args:
        video_path: 업로드할 MP4 파일 경로
        title: 영상 제목 (#Shorts 자동 추가)
        description: 영상 설명
        tags: 태그 목록
        privacy: "public" | "private" | "unlisted"

    Returns:
        video_id 또는 실패 시 None
    """
    try:
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        logger.error(
            "필요 라이브러리 없음: pip install google-api-python-client google-auth-oauthlib google-auth-httplib2"
        )
        return None

    if not video_path.exists():
        logger.error(f"영상 파일 없음: {video_path}")
        return None

    try:
        creds = _get_credentials()
        youtube = build("youtube", "v3", credentials=creds)

        # YouTube Shorts 인식을 위해 #Shorts 추가
        shorts_title = title if "#Shorts" in title else f"{title} #Shorts"
        shorts_description = f"{description}\n\n#Shorts #Korea #Korean"

        body = {
            "snippet": {
                "title": shorts_title[:100],
                "description": shorts_description,
                "tags": tags,
                "categoryId": _CATEGORY_PEOPLE,
            },
            "status": {
                "privacyStatus": privacy,
                "selfDeclaredMadeForKids": False,
            },
        }

        media = MediaFileUpload(
            str(video_path),
            mimetype="video/mp4",
            resumable=True,
            chunksize=5 * 1024 * 1024,  # 5MB 청크
        )

        logger.info(f"YouTube 업로드 시작: {shorts_title}")
        request = youtube.videos().insert(
            part=",".join(body.keys()),
            body=body,
            media_body=media,
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                logger.info(f"업로드 진행: {int(status.progress() * 100)}%")

        video_id = response["id"]
        logger.info(f"업로드 완료: https://youtube.com/shorts/{video_id}")
        return video_id

    except Exception as e:
        logger.error(f"YouTube 업로드 실패: {e}", exc_info=True)
        return None
