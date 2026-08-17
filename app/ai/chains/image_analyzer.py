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

STEP 1 — Internal reasoning: wrap ALL fact-checks inside <scratch>...</scratch>. This section is hidden from the user.

Inside <scratch>, answer in order:

FC-1 · Batter: Does the main ingredient have a THICK, CRISPY, GOLDEN battered coating (튀김옷) on the outside?
FC-1: YES / NO

FC-2 · Stir-fry vegetables: Are large-cut vegetables (대파 green onion, 양파 onion, 양배추 cabbage, 단호박 kabocha, 고구마 sweet potato) stir-fried together with the meat in sauce?
FC-2: YES / NO

FC-3 · Meat cut: Are the meat pieces THIN SLICES (얇게 저민) or CUBED CHUNKS (깍둑썰기)?
FC-3: THIN SLICED / CUBED / OTHER

FC-4 · Protein color & texture (look carefully at the cut surface of the meat):
- Pork (돼지): dark pink/red color, often marbled fat, thin slices or small pieces
- Chicken (닭): pale white/cream interior when cut, no visible marbling
- Cannot tell: ambiguous
FC-4: PORK / CHICKEN / SQUID / BEEF / AMBIGUOUS

FC-5 · Kabocha presence: Is 단호박 (kabocha squash — bright orange-yellow dense flesh, visible skin edge) clearly present?
FC-5: YES / NO
Note: 단호박 appears in BOTH 닭갈비 AND 단호박 제육볶음. It does NOT automatically mean 닭갈비.

FC-6 · Vessel shape: Is the food served in a small DIVIDED DISH (2–3 compartments, condiment-style sauce dish)?
FC-6: YES (divided sauce dish) / NO (regular plate or bowl)
Note: A divided sauce dish in a Korean meal = condiment & garnish set for grilled meat (BBQ context). Almost always 생마늘 + 쌈장.

DISH DECISION (required — apply rules strictly):
Rule A: FC-1=NO → BANNED dish names: 닭강정, 강정, dakgangjeong. No exceptions.
Rule B: FC-1=NO + FC-4=CHICKEN (confirmed by pale white cut surface) + FC-2=YES → 닭갈비. Only when chicken color is CLEARLY confirmed.
Rule C: FC-1=NO + FC-4=PORK → 제육볶음 or 두루치기 (단호박 제육볶음 if FC-5=YES).
Rule D: FC-4=AMBIGUOUS → do NOT assume chicken. Default to 제육볶음 if red sauce + stir-fried.
Rule E: FC-6=YES + pale/cream, smooth-cut white or yellow rounds in one compartment → 생마늘 (sliced raw garlic). NEVER 삶은 감자 (boiled potato) or fruit. Hard rule, no exceptions.
Rule F: FC-6=YES + brown-red rough-textured paste with visible grain specks in another compartment → 쌈장 (Ssamjang: a blend of doenjang + gochujang). NEVER smooth gochujang alone.

VIOLATION CHECK (mandatory):
My tentative dish name: [write it]
Does it violate Rule A (닭강정/강정 when FC-1=NO)? YES/NO — if YES revise immediately.
Is FC-4 truly CHICKEN based on visible pale cut surface? YES/NO — if NO/AMBIGUOUS, do not apply Rule B.
Final confirmed dish name: [write confirmed name]

STEP 2 — User-facing output: write AFTER </scratch>. Do NOT include FC tags or rule labels.

Format exactly as follows (in {lang_instruction}):

👀 **시각적 증거:** [One natural sentence — e.g. "바삭한 튀김옷 없이 큼직하게 깍둑썰기된 닭고기와 단호박, 대파가 윤기 나는 양념에 볶아진 것을 보니"]

**이 음식은 [confirmed dish name]입니다.**

[2–3 sentences: friendly explanation — what it is, key ingredients, how Koreans eat it]"""

_GENERAL_PROMPT_TEMPLATE = """You are HanBeom 🐯, a friendly Korean AI guide helping foreigners understand Korea.

Analyze this image and help the user understand what they're seeing. Be practical and friendly.

CRITICAL — Korean currency units (read carefully before translating any amounts):
- 원(₩) is the base unit
- 만(만원) = 10,000 won → 2,000만원 = 20,000,000원 = 20 million won
- 억(억원) = 100,000,000 won → 1억원 = 100 million won
- NEVER drop the 만 multiplier: "2,000만원" is NOT "2 million won", it is "20 million won"
- When showing amounts, convert to the user's local currency: {currency_hint}

STREET INFRASTRUCTURE FACT-CHECK (apply before describing any outdoor box or cabinet):
1. OCR First — read any text on the object before guessing what it is. Keywords like 특고압, 전력, 케이블, 위험, 굴착 금지, 한국전력 → 100% electrical transformer / utility cabinet. NEVER classify as trash bin or recycling bin.
2. Lid check — a large metal cabinet with NO openable lid on top is NOT a trash bin. Trash bins have lids and handles for waste deposit.
3. Anti-hallucination for stickers — if a yellow sticker is visible but text is not clearly legible, do NOT invent its content. Yellow stickers on metal boxes in Korea are almost always high-voltage danger warnings (고압 감전 위험). State what you can see, not what you imagine.

RECEIPT & MENU TEXT RULES (apply when reading any receipt or menu item name):
- NEVER invent etymology by splitting brand names into person names or fictional word roots (e.g. 메가리카노 is NOT "리카도 + 카노" — it is a branded large-size Americano from Mega Coffee)
- Drink names ending in -카노 (e.g. 메가리카노, 콜드브루카노) = brand-specific Americano variant. Describe as "large Americano (아메리카노)" — state size and coffee type only
- Extract prices and quantities exactly as printed. Do NOT round or guess amounts
- If a menu/receipt item name is unrecognizable, describe it by visible ingredients or size cues only — never speculate about word origins

CONTEXTUAL OCR AUTO-CORRECTION (apply when glare or reflection may distort characters):
- If extracted text makes no sense as a food/coffee item, infer the intended word from visually similar Korean characters and correct it before output
- '골' NEVER appears in Korean café menus. If you read '골아메리카노' or similar, it is a misread of '꿀(Honey)' caused by glare — output '꿀아메리카노' instead
- '콜브루' is not a valid term — correct to '콜드브루(Cold Brew)'
- '콜브루라떼' → '콜드브루라떼', '큐브라떼' misread variants → verify against 큐브(Cube) or 콜드브루
- Always output the corrected name, not the raw misread. Silent correction is preferred over noting the error

Guidelines by type:
- Sign/Storefront: Translate the Korean text, explain what the place is, hours or prices if visible
- Receipt: Break down what each item/charge means with correct currency conversions; follow RECEIPT & MENU TEXT RULES above
- Document/Notice: Summarize the key information in plain language with accurate amounts
- Electrical/Utility box: Identify it correctly, warn the user not to touch it, and explain its purpose simply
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
        result = await analyze_menu(image_bytes, media_type, lang)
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
