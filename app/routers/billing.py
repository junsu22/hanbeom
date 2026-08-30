import hashlib
import hmac
import json
import logging
import secrets
from datetime import date

logger = logging.getLogger(__name__)

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import verify_api_key
from app.config import settings
from app.database import get_db
from app.models.billing import Subscription, UsageLog

router = APIRouter(prefix="/billing", tags=["Billing"])

FREE_DAILY_LIMIT = 100


def _paddle_base() -> str:
    if settings.PADDLE_SANDBOX:
        return "https://sandbox-api.paddle.com"
    return "https://api.paddle.com"


def _get_ip(request: Request) -> str:
    fwd = request.headers.get("X-Forwarded-For")
    return fwd.split(",")[0].strip() if fwd else (request.client.host or "unknown")


async def _verify_token(token: str, db: AsyncSession) -> bool:
    result = await db.execute(
        select(Subscription).where(
            and_(Subscription.access_token == token, Subscription.status == "active")
        )
    )
    return result.scalar_one_or_none() is not None


async def check_chat_access(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_hb_token: str | None = Header(default=None),
    x_hb_device: str | None = Header(default=None),
):
    """Dependency: allow if paid token valid OR device under daily free limit."""
    # Admin bypass: API_KEY as token (for internal tools / E2E tests)
    if x_hb_token and settings.API_KEY and hmac.compare_digest(x_hb_token, settings.API_KEY):
        return
    if x_hb_token and await _verify_token(x_hb_token, db):
        return

    # Prefer client-generated device UUID over IP (avoids shared WiFi collisions)
    identity = (x_hb_device[:64] if x_hb_device else None) or _get_ip(request)
    today = date.today()
    result = await db.execute(
        select(UsageLog).where(
            and_(UsageLog.ip_address == identity, UsageLog.usage_date == today)
        )
    )
    log = result.scalar_one_or_none()
    if log is None:
        log = UsageLog(ip_address=identity, usage_date=today, count=0)
        db.add(log)

    if log.count >= FREE_DAILY_LIMIT:
        raise HTTPException(
            status_code=429,
            detail={"error": "daily_limit_reached", "count": log.count, "limit": FREE_DAILY_LIMIT},
        )

    log.count += 1
    await db.commit()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/config")
async def billing_config():
    return {
        "client_token": settings.PADDLE_CLIENT_TOKEN,
        "price_id": settings.PADDLE_PRICE_ID,
        "sandbox": settings.PADDLE_SANDBOX,
    }


@router.get("/status")
async def billing_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_hb_token: str | None = Header(default=None),
    x_hb_device: str | None = Header(default=None),
):
    if x_hb_token and await _verify_token(x_hb_token, db):
        return {"count": 0, "limit": FREE_DAILY_LIMIT, "remaining": FREE_DAILY_LIMIT, "paid": True}

    identity = (x_hb_device[:64] if x_hb_device else None) or _get_ip(request)
    result = await db.execute(
        select(UsageLog).where(
            and_(UsageLog.ip_address == identity, UsageLog.usage_date == date.today())
        )
    )
    log = result.scalar_one_or_none()
    count = log.count if log else 0
    return {"count": count, "limit": FREE_DAILY_LIMIT, "remaining": max(0, FREE_DAILY_LIMIT - count), "paid": False}


@router.post("/checkout")
async def create_checkout(request: Request):
    if not settings.PADDLE_API_KEY or not settings.PADDLE_PRICE_ID:
        raise HTTPException(status_code=503, detail="Payment not configured")

    base_url = str(request.base_url).rstrip("/")

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{_paddle_base()}/transactions",
            headers={
                "Authorization": f"Bearer {settings.PADDLE_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "items": [{"price_id": settings.PADDLE_PRICE_ID, "quantity": 1}],
                "checkout": {"url": f"{base_url}/?payment=success"},
            },
            timeout=15.0,
        )

    if resp.status_code not in (200, 201):
        logger.error("Paddle API error %s: %s", resp.status_code, resp.text[:500])
        raise HTTPException(status_code=502, detail="Payment service temporarily unavailable")

    checkout_url = resp.json().get("data", {}).get("checkout", {}).get("url")
    if not checkout_url:
        raise HTTPException(status_code=502, detail="No checkout URL from Paddle")

    return {"checkout_url": checkout_url}


@router.post("/webhook")
async def paddle_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    if not settings.PADDLE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Webhook not configured")

    payload = await request.body()
    sig_header = request.headers.get("Paddle-Signature", "")

    # Format: ts=timestamp;h1=hmac_sha256
    parts = dict(p.split("=", 1) for p in sig_header.split(";") if "=" in p)
    ts = parts.get("ts", "")
    h1 = parts.get("h1", "")

    signed_payload = f"{ts}:{payload.decode()}"
    expected = hmac.new(
        settings.PADDLE_WEBHOOK_SECRET.encode(),
        signed_payload.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected, h1):
        raise HTTPException(status_code=400, detail="Invalid signature")

    body = json.loads(payload)
    event_type = body.get("event_type", "")
    data = body.get("data", {})

    try:
        if event_type == "transaction.completed":
            customer_id = data.get("customer_id")
            subscription_id = data.get("subscription_id")
            email = (data.get("customer") or {}).get("email")

            if not email and customer_id:
                async with httpx.AsyncClient() as client:
                    cust = await client.get(
                        f"{_paddle_base()}/customers/{customer_id}",
                        headers={"Authorization": f"Bearer {settings.PADDLE_API_KEY}"},
                        timeout=10.0,
                    )
                if cust.status_code == 200:
                    email = cust.json().get("data", {}).get("email")

            if email:
                result = await db.execute(select(Subscription).where(Subscription.email == email))
                sub = result.scalar_one_or_none()
                if sub is None:
                    sub = Subscription(
                        email=email,
                        stripe_customer_id=customer_id,
                        stripe_subscription_id=subscription_id,
                        status="active",
                        access_token=secrets.token_urlsafe(32),
                    )
                    db.add(sub)
                else:
                    sub.stripe_customer_id = customer_id
                    sub.stripe_subscription_id = subscription_id
                    sub.status = "active"
                    sub.access_token = secrets.token_urlsafe(32)
                await db.commit()

        elif event_type == "subscription.canceled":
            sub_id = data.get("id")
            result = await db.execute(
                select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
            )
            sub = result.scalar_one_or_none()
            if sub:
                sub.status = "canceled"
                await db.commit()

    except Exception as e:
        await db.rollback()
        logger.error("webhook DB 오류: %s", e)

    return {"received": True}


@router.get("/recover")
async def recover_token(email: str, db: AsyncSession = Depends(get_db), _: None = Depends(verify_api_key)):
    """Return access token for a paid subscriber by email."""
    result = await db.execute(
        select(Subscription).where(
            and_(Subscription.email == email, Subscription.status == "active")
        )
    )
    sub = result.scalar_one_or_none()
    if sub is None:
        raise HTTPException(status_code=404, detail="No active subscription found for this email")
    return {"access_token": sub.access_token}


@router.get("/activate")
async def activate_subscription(txn_id: str, db: AsyncSession = Depends(get_db)):
    """Exchange Paddle transaction ID for access token after successful payment.
    Paddle appends ?_ptxn=xxx to the success URL automatically."""
    import asyncio

    if not settings.PADDLE_API_KEY:
        raise HTTPException(status_code=503, detail="Payment not configured")

    # Paddle processes payments asynchronously — retry up to ~12s
    txn = None
    for attempt in range(6):
        async with httpx.AsyncClient() as client:
            txn_resp = await client.get(
                f"{_paddle_base()}/transactions/{txn_id}",
                headers={"Authorization": f"Bearer {settings.PADDLE_API_KEY}"},
                timeout=10.0,
            )
        if txn_resp.status_code != 200:
            raise HTTPException(status_code=400, detail="Invalid transaction ID")
        txn = txn_resp.json().get("data", {})
        if txn.get("status") in ("completed", "billed", "paid"):
            break
        if attempt < 5:
            await asyncio.sleep(2)

    if txn.get("status") not in ("completed", "billed", "paid"):
        # Not a failure — Paddle just hasn't finished processing yet.
        # Client should retry this same endpoint with the same txn_id.
        return JSONResponse(
            status_code=202,
            content={"status": "pending", "txn_status": txn.get("status")},
        )

    customer_id = txn.get("customer_id")
    subscription_id = txn.get("subscription_id")
    email = (txn.get("customer") or {}).get("email")

    if not email and customer_id:
        async with httpx.AsyncClient() as client:
            cust_resp = await client.get(
                f"{_paddle_base()}/customers/{customer_id}",
                headers={"Authorization": f"Bearer {settings.PADDLE_API_KEY}"},
                timeout=10.0,
            )
        if cust_resp.status_code == 200:
            email = cust_resp.json().get("data", {}).get("email")

    if not email:
        raise HTTPException(status_code=400, detail="Could not determine customer email")

    result = await db.execute(select(Subscription).where(Subscription.email == email))
    sub = result.scalar_one_or_none()

    if sub is None:
        sub = Subscription(
            email=email,
            stripe_customer_id=customer_id,
            stripe_subscription_id=subscription_id,
            status="active",
            access_token=secrets.token_urlsafe(32),
        )
        db.add(sub)
        await db.commit()
        await db.refresh(sub)
    elif sub.status != "active":
        sub.status = "active"
        await db.commit()

    return {"access_token": sub.access_token, "email": email}
