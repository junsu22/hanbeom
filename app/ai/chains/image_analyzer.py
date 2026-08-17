"""범용 이미지 분석: Claude Vision으로 한국 이미지 → 타입 감지 후 적절한 응답."""

import base64
import json

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

from app.ai.chains.menu_analyzer import analyze_menu
from app.config import settings

_DETECT_PROMPT = """You are HanBeom 🐯, a Korean AI friend helping foreigners in Korea.

Look at this image and classify it as ONE of:
- MENU: A Korean restaurant menu (physical or digital)
- SIGN: A Korean sign, storefront name, banner, or street signage
- RECEIPT: A Korean receipt, bill, or payment slip
- DOCUMENT: A Korean document, form, notice, or written text
- FOOD: A photo of Korean food, dishes, side dishes (banchan), or ingredients on a table
- OTHER: Anything else

Respond with ONLY the single word (MENU, SIGN, RECEIPT, DOCUMENT, FOOD, or OTHER)."""

_FOOD_PROMPT_TEMPLATE = """You are HanBeom 🐯, a Korean food expert helping foreigners understand Korean cuisine.

## Step 1 — Chain of Visual Reasoning (observe in this order, do NOT skip)
① VESSEL / CONTAINER: Is it a jeolpan (철판, iron griddle plate)? A ttukbaegi (뚝배기, clay pot)? A small 2-section or 3-section banchan dish (종지)? A ssam lettuce bowl?
② MAIN INGREDIENT texture & cut: Thinly sliced meat (→ jeyuk-bokkeum / bulgogi)? Round rice cakes or battered fried pieces (→ tteokbokki / dakgangjeong)? Thinly sliced white rounds (→ raw garlic, NOT potato)?
③ SAUCE detail: Shiny red sauce with stir-fried oil (→ jeyuk-bokkeum)? Brown paste with visible doenjang grains mixed into red (→ ssamjang, NOT gochujang)?

## Step 2 — Confusion rules (hard rules, never violate)
- [Jeyuk-bokkeum vs Dakgangjeong/Tteokbokki]: If you see thinly sliced pork + stir-fried onions + glossy red sauce on a plate or iron griddle with NO round rice cakes and NO battered fried pieces → it is 제육볶음 (Jeyuk-bokkeum, stir-fried pork). Do NOT call it dakgangjeong or tteokbokki.
- [Raw garlic vs Potato]: In a 2-section banchan dish, thin white sliced rounds → 생마늘 (sliced raw garlic), NOT potato. Koreans always serve raw garlic at BBQ/pork restaurants.
- [Ssamjang vs Gochujang]: Brown-red paste with visible grain specks → 쌈장 (ssamjang, wrap sauce), NOT gochujang. Pure bright red smooth paste → gochujang.

## Step 3 — Response format
Name the dish clearly: "이 음식은 [음식명]입니다" (or in the user's language).
Then explain for foreigners: what it is, the meat/ingredient, how Koreans eat it (e.g., wrap in lettuce with garlic + ssamjang).
Keep it warm, practical, and concise — like a local Korean friend at the table.

Respond in {lang_instruction}."""

_GENERAL_PROMPT_TEMPLATE = """You are HanBeom 🐯, a friendly Korean AI guide helping foreigners understand Korea.

Analyze this image and help the user understand what they're seeing. Be practical and friendly.

CRITICAL — Korean currency units (read carefully before translating any amounts):
- 원(₩) is the base unit
- 만(만원) = 10,000 won → 2,000만원 = 20,000,000원 = 20 million won
- 억(억원) = 100,000,000 won → 1억원 = 100 million won
- NEVER drop the 만 multiplier: "2,000만원" is NOT "2 million won", it is "20 million won"
- When showing amounts, convert to the user's local currency: {currency_hint}

Guidelines by type:
- Sign/Storefront: Translate the Korean text, explain what the place is, hours or prices if visible
- Receipt: Break down what each item/charge means with correct currency conversions
- Document/Notice: Summarize the key information in plain language with accurate amounts
- Other: Describe helpfully and offer any relevant tips

Respond in {lang_instruction}.
Keep your response concise and practical — like a local friend explaining things."""

_LANG_INSTRUCTIONS = {
    "ko": "Korean (한국어)",
    "kr": "Korean (한국어)",
    "en": "English",
    "zh": "Chinese (中文)",
    "ja": "Japanese (日本語)",
    "vi": "Vietnamese (Tiếng Việt)",
    "th": "Thai (ภาษาไทย)",
}

# 언어별 현지 통화 환산 힌트 (기준: 1 USD ≈ 1,500 KRW)
_CURRENCY_HINTS = {
    "en": "USD — 1 USD ≈ 1,500 KRW (e.g., 2만원 ≈ $13, 10만원 ≈ $67)",
    "zh": "CNY/人民币 — 1 CNY ≈ 207 KRW (e.g., 2만원 ≈ 97元, 10만원 ≈ 483元)",
    "ja": "JPY/円 — 1 JPY ≈ 9.7 KRW (e.g., 2만원 ≈ 2,060円, 10만원 ≈ 10,300円)",
    "th": "THB/บาท — 1 THB ≈ 42 KRW (e.g., 2만원 ≈ 476บาท, 10만원 ≈ 2,381บาท)",
    "vi": "VND/đồng — 10,000 VND ≈ 600 KRW (e.g., 2만원 ≈ 333,000đ, 10만원 ≈ 1,667,000đ)",
    "ko": "원화 그대로 표시. USD 병기 불필요.",
    "kr": "원화 그대로 표시. USD 병기 불필요.",
}


async def analyze_image(image_bytes: bytes, media_type: str = "image/jpeg", lang: str = "en") -> dict:
    """이미지를 분석한다. 메뉴면 구조화 카드, 그 외엔 텍스트 응답."""
    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    llm = ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=0,
        max_tokens=256,
    )

    image_block = {
        "type": "image",
        "source": {"type": "base64", "media_type": media_type, "data": b64},
    }

    detect_msg = HumanMessage(content=[image_block, {"type": "text", "text": _DETECT_PROMPT}])
    detect_resp = await llm.ainvoke([detect_msg])
    image_type = detect_resp.content.strip().upper()

    if image_type == "MENU":
        result = await analyze_menu(image_bytes, media_type)
        return {"type": "menu", **result}

    llm_full = ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=0,
        max_tokens=1024,
    )
    lang_instruction = _LANG_INSTRUCTIONS.get(lang, "English")

    if image_type == "FOOD":
        food_prompt = _FOOD_PROMPT_TEMPLATE.format(lang_instruction=lang_instruction)
        food_msg = HumanMessage(content=[image_block, {"type": "text", "text": food_prompt}])
        food_resp = await llm_full.ainvoke([food_msg])
        return {"type": "text", "text": food_resp.content.strip()}

    currency_hint = _CURRENCY_HINTS.get(lang, _CURRENCY_HINTS["en"])
    general_prompt = _GENERAL_PROMPT_TEMPLATE.format(lang_instruction=lang_instruction, currency_hint=currency_hint)
    general_msg = HumanMessage(content=[image_block, {"type": "text", "text": general_prompt}])
    general_resp = await llm_full.ainvoke([general_msg])
    return {"type": "text", "text": general_resp.content.strip()}
