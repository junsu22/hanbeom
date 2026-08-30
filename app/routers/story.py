from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.story import StoryUnlock
from app.services.story_content import (
    FREE_STORY_KEY,
    STORIES,
    UNLOCK_WAIT_HOURS,
    get_today_fortune,
)

router = APIRouter(prefix="/story", tags=["Story"])


def _get_device_id(request: Request, x_hb_device: str | None) -> str:
    if x_hb_device:
        return x_hb_device[:64]
    fwd = request.headers.get("X-Forwarded-For")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host or "unknown"))[:64]


def _localized(field: dict, lang: str) -> str:
    return field.get(lang, field.get("en", ""))


async def _unlock_status(db: AsyncSession, device_id: str, key: str) -> dict:
    if STORIES[key]["free"]:
        return {"status": "unlocked", "remaining_seconds": 0}

    result = await db.execute(
        select(StoryUnlock).where(
            and_(StoryUnlock.device_id == device_id, StoryUnlock.story_key == key)
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        return {"status": "locked", "remaining_seconds": None}

    requested_at = row.requested_at
    if requested_at.tzinfo is None:
        requested_at = requested_at.replace(tzinfo=timezone.utc)
    elapsed = datetime.now(timezone.utc) - requested_at
    wait = timedelta(hours=UNLOCK_WAIT_HOURS)
    if elapsed >= wait:
        return {"status": "unlocked", "remaining_seconds": 0}
    return {"status": "waiting", "remaining_seconds": int((wait - elapsed).total_seconds())}


@router.get("/list")
async def list_stories(
    request: Request,
    lang: str = "en",
    db: AsyncSession = Depends(get_db),
    x_hb_device: str | None = Header(default=None),
):
    device_id = _get_device_id(request, x_hb_device)
    items = []
    for key, story in sorted(STORIES.items(), key=lambda kv: kv[1]["order"]):
        status = await _unlock_status(db, device_id, key)
        items.append(
            {
                "key": key,
                "category": story["category"],
                "free": story["free"],
                "title": _localized(story["title"], lang),
                "summary": _localized(story["summary"], lang),
                **status,
            }
        )
    return {"stories": items}


@router.get("/fortune/today")
async def fortune_today(
    request: Request,
    lang: str = "en",
    x_hb_device: str | None = Header(default=None),
):
    device_id = _get_device_id(request, x_hb_device)
    return get_today_fortune(device_id, lang)


@router.get("/{key}")
async def get_story(
    key: str,
    request: Request,
    lang: str = "en",
    db: AsyncSession = Depends(get_db),
    x_hb_device: str | None = Header(default=None),
):
    story = STORIES.get(key)
    if not story:
        raise HTTPException(status_code=404, detail="Unknown story")

    device_id = _get_device_id(request, x_hb_device)
    status = await _unlock_status(db, device_id, key)
    if status["status"] != "unlocked":
        raise HTTPException(status_code=403, detail="Story is still locked")

    return {
        "key": key,
        "category": story["category"],
        "title": _localized(story["title"], lang),
        "text": _localized(story["text"], lang),
    }


@router.post("/{key}/unlock")
async def unlock_story(
    key: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_hb_device: str | None = Header(default=None),
):
    story = STORIES.get(key)
    if not story:
        raise HTTPException(status_code=404, detail="Unknown story")
    if story["free"] or key == FREE_STORY_KEY:
        return {"status": "unlocked", "remaining_seconds": 0}

    device_id = _get_device_id(request, x_hb_device)
    result = await db.execute(
        select(StoryUnlock).where(
            and_(StoryUnlock.device_id == device_id, StoryUnlock.story_key == key)
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        row = StoryUnlock(device_id=device_id, story_key=key)
        db.add(row)
        await db.commit()
        await db.refresh(row)

    return await _unlock_status(db, device_id, key)
