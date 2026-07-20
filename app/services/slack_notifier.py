"""미답변 Slack 자동 알림."""

import logging

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from app.config import settings

logger = logging.getLogger(__name__)


def _get_slack_client() -> WebClient | None:
    if not settings.SLACK_BOT_TOKEN:
        return None
    return WebClient(token=settings.SLACK_BOT_TOKEN)


async def notify_no_result(question: str, company_code: str):
    """미답변 질문을 Slack 채널에 알림한다."""
    client = _get_slack_client()
    if not client or not settings.SLACK_CHANNEL_ID:
        logger.debug("Slack not configured, skipping notification")
        return

    text = (
        f":warning: *미답변 질문 감지*\n"
        f"• 회사: `{company_code}`\n"
        f"• 질문: {question}"
    )

    try:
        client.chat_postMessage(
            channel=settings.SLACK_CHANNEL_ID,
            text=text,
        )
    except SlackApiError as e:
        logger.error(f"Slack notification failed: {e.response['error']}")
