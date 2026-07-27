import secrets
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.billing import Subscription, UsageLog

router = APIRouter(prefix="/billing", tags=["Billing"])

FREE_DAILY_LIMIT = 10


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
):
    """Dependency: allow if paid token valid OR IP under daily free limit."""
    if x_hb_token and await _verify_token(x_hb_token, db):
        return  # paid user — no limit

    ip = _get_ip(request)
    today = date.today()
    result = await db.execute(
        select(UsageLog).where(
            and_(UsageLog.ip_address == ip, UsageLog.usage_date == today)
        )
    )
    log = result.scalar_one_or_none()
    if log is None:
        log = UsageLog(ip_address=ip, usage_date=today, count=0)
        db.add(log)

    if log.count >= FREE_DAILY_LIMIT:
        raise HTTPException(
            status_code=429,
            detail={"error": "daily_limit_reached", "count": log.count, "limit": FREE_DAILY_LIMIT},
        )

    log.count += 1
    await db.commit()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/status")
async def billing_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_hb_token: str | None = Header(default=None),
):
    if x_hb_token and await _verify_token(x_hb_token, db):
        return {"count": 0, "limit": FREE_DAILY_LIMIT, "remaining": FREE_DAILY_LIMIT, "paid": True}

    ip = _get_ip(request)
    result = await db.execute(
        select(UsageLog).where(
            and_(UsageLog.ip_address == ip, UsageLog.usage_date == date.today())
        )
    )
    log = result.scalar_one_or_none()
    count = log.count if log else 0
    return {"count": count, "limit": FREE_DAILY_LIMIT, "remaining": max(0, FREE_DAILY_LIMIT - count), "paid": False}


@router.post("/checkout")
async def create_checkout(request: Request):
    if not settings.STRIPE_SECRET_KEY or not settings.STRIPE_PRICE_ID:
        raise HTTPException(status_code=503, detail="Payment not configured")
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
    except ImportError:
        raise HTTPException(status_code=503, detail="Stripe not available")

    base_url = str(request.base_url).rstrip("/")
    session = stripe.checkout.Session.create(
        mode="subscription",
        payment_method_types=["card"],
        line_items=[{"price": settings.STRIPE_PRICE_ID, "quantity": 1}],
        success_url=f"{base_url}/?payment=success&session_id={{CHECKOUT_SESSION_ID}}",
        cancel_url=f"{base_url}/?payment=cancelled",
    )
    return {"checkout_url": session.url}


@router.post("/webhook")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    if not settings.STRIPE_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="Webhook not configured")
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
    except ImportError:
        raise HTTPException(status_code=503, detail="Stripe not available")

    payload = await request.body()
    sig = request.headers.get("stripe-signature", "")
    try:
        event = stripe.Webhook.construct_event(payload, sig, settings.STRIPE_WEBHOOK_SECRET)
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="Invalid signature")

    etype = event["type"]
    if etype == "checkout.session.completed":
        obj = event["data"]["object"]
        email = obj.get("customer_email") or (obj.get("customer_details") or {}).get("email")
        if email:
            result = await db.execute(select(Subscription).where(Subscription.email == email))
            sub = result.scalar_one_or_none()
            if sub is None:
                sub = Subscription(
                    email=email,
                    stripe_customer_id=obj.get("customer"),
                    stripe_subscription_id=obj.get("subscription"),
                    status="active",
                    access_token=secrets.token_urlsafe(32),
                )
                db.add(sub)
            else:
                sub.stripe_customer_id = obj.get("customer")
                sub.stripe_subscription_id = obj.get("subscription")
                sub.status = "active"
            await db.commit()

    elif etype in ("customer.subscription.deleted", "customer.subscription.paused"):
        sub_id = event["data"]["object"].get("id")
        result = await db.execute(
            select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
        )
        sub = result.scalar_one_or_none()
        if sub:
            sub.status = "canceled"
            await db.commit()

    return {"received": True}


@router.get("/activate")
async def activate_subscription(session_id: str, db: AsyncSession = Depends(get_db)):
    """Exchange Stripe checkout session_id for an access token after payment."""
    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Payment not configured")
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
    except ImportError:
        raise HTTPException(status_code=503, detail="Stripe not available")

    try:
        session_obj = stripe.checkout.Session.retrieve(session_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid session_id")

    email = session_obj.get("customer_email") or (session_obj.get("customer_details") or {}).get("email")
    if not email:
        raise HTTPException(status_code=400, detail="No email in session")

    result = await db.execute(select(Subscription).where(Subscription.email == email))
    sub = result.scalar_one_or_none()
    if sub is None or sub.status != "active":
        raise HTTPException(status_code=404, detail="Active subscription not found")

    return {"access_token": sub.access_token, "email": email}
