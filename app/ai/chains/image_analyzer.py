"""범용 이미지 분석: Claude Vision으로 한국 이미지 → 타입 감지 후 적절한 응답."""

import base64
import json
import re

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

_FOOD_PROMPT_TEMPLATE = """You are HanBeom 🐯, a Korean food expert. Identify Korean dishes with precision.

STEP 1 — Internal reasoning: wrap ALL fact-checks inside <scratch>...</scratch>. This section will be hidden from the user.

Inside <scratch>, answer each item:

FC-1 · Batter: Does the main ingredient have a THICK, CRISPY, GOLDEN battered coating (튀김옷)?
FC-1: YES / NO

FC-2 · Stir-fry vegetables: Are large-cut vegetables (대파 green onion, 양파 onion, 양배추 cabbage) stir-fried together with the meat, coated in sauce?
FC-2: YES / NO

FC-3 · Meat cut: Are the meat pieces THIN SLICES (얇게 저민) or CUBED CHUNKS (깍둑썰기)?
FC-3: THIN SLICED / CUBED / OTHER

FC-4 · Pale flat chunks in red stir-fry: If large flat pale-yellow or white chunks appear in a red stir-fry — are they soft/translucent (→ 양배추 cabbage or 양파 onion) or dense bright-orange wedges with visible skin (→ 단호박 kabocha squash)?
FC-4: CABBAGE_OR_ONION / KABOCHA / NA

Apply hard rules inside <scratch>:
- FC-1=NO → forbidden: 닭강정, fried chicken, any battered dish
- FC-1=NO + FC-2=YES + FC-3=THIN SLICED → 제육볶음 or 두루치기 (stir-fried pork)
- FC-4=CABBAGE_OR_ONION → do NOT write 단호박 in the answer
- Thin white rounds in a small 2-section banchan dish → 생마늘 (raw garlic), never potato
- Brown-red paste with grain specks → 쌈장 (ssamjang), never gochujang

STEP 2 — User-facing output: write AFTER </scratch>. Do NOT include any FC tags.

Format exactly as follows (in {lang_instruction}):

👀 **시각적 증거:** [One natural sentence describing what you observed — e.g. "바삭한 튀김옷 없이 얇게 썰린 고기와 큼직한 양파·양배추가 볶아진 것을 보니"]

**이 음식은 [음식명]입니다.**

[2–3 sentences: friendly explanation for foreigners — what it is, key ingredients, how Koreans eat it]"""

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

_SCRATCH_RE = re.compile(r"<scratch>.*?</scratch>", re.DOTALL | re.IGNORECASE)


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
        # <scratch>...</scratch> 내부 팩트체크 블록은 유저에게 노출하지 않음
        clean = _SCRATCH_RE.sub("", food_resp.content).strip()
        return {"type": "text", "text": clean}

    currency_hint = _CURRENCY_HINTS.get(lang, _CURRENCY_HINTS["en"])
    general_prompt = _GENERAL_PROMPT_TEMPLATE.format(lang_instruction=lang_instruction, currency_hint=currency_hint)
    general_msg = HumanMessage(content=[image_block, {"type": "text", "text": general_prompt}])
    general_resp = await llm_full.ainvoke([general_msg])
    return {"type": "text", "text": general_resp.content.strip()}
