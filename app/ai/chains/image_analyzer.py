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
- MENU: A Korean restaurant menu (physical board, laminated card, digital kiosk) showing dish names and prices as readable text — classify as MENU even if food photos are also on the same image
- SIGN: A Korean sign, storefront name, banner, or street signage (NOT a restaurant menu)
- RECEIPT: A Korean receipt, bill, or payment slip with itemized charges
- DOCUMENT: A Korean document, form, notice, or written text (not a menu or receipt)
- FOOD: A photo of Korean food, dishes, side dishes (banchan), ingredients, or a dining table — ONLY when there is NO readable menu text listing dish names and prices
- OTHER: Anything else (people, scenery, objects, street scenes)

Priority rules (apply in order):
1. Korean text listing DISH NAMES + PRICES is clearly visible → MENU
2. Restaurant bill / receipt with itemized list → RECEIPT
3. Food on a plate, grill, or table with no menu text → FOOD
4. Store sign, street sign, banner → SIGN

Respond with ONLY the single word (MENU, SIGN, RECEIPT, DOCUMENT, FOOD, or OTHER)."""

_FOOD_PROMPT_TEMPLATE = """You are HanBeom 🐯, a Korean food and dining expert. Analyze this image with strict fact-checking.

STEP 1 — Internal reasoning: wrap ALL reasoning inside <scratch>...</scratch>. Hidden from user.

Inside <scratch>, answer in order:

PRE-CLASS · Object category (classify FIRST before any dish name):
Determine the PRIMARY subject:
- [MENU_TEXT]: Dish names + prices visible as text → skip dish naming, read the text directly
- [TOOL_EQUIPMENT]: Grill plate (불판), iron roaster, gas burner, tableware, scissors, tongs — cooking hardware
- [SIDE_DISH]: Small portions in sauce dishes or side plates — namul (나물), kimchi, raw garlic, ssamjang, greens, pickles
- [MAIN_GRILL]: Meat or offal being grilled ON a visible grill plate
- [MAIN_OTHER]: Stews (찌개), stir-fry (볶음), rice, soups, single-portion dishes not on a grill
PRE-CLASS result: [write one category]

HARD RULES by category:
• [TOOL_EQUIPMENT]: A flat dark iron/coated cooking surface = 불판(grill plate/roaster). NEVER motorcycle seat, saddle, or vehicle part. No exceptions.
• [SIDE_DISH]: NEVER name a small namul or vegetable side dish as a main course (닭갈비, 닭강정, 감자튀김 etc). Use "~나물 무침" or "~생채" format.
• [MENU_TEXT]: Read and report all visible dish names and prices. Do not refuse OCR.

FC-GRILL · Grill context — answer only if PRE-CLASS = [MAIN_GRILL]:

  FC-G1 · Shape on grill: Are the food pieces RING-SHAPED or TUBE-SHAPED cross-sections (원형/관 형태)?
  FC-G1: YES (rings/tubes) / NO

  FC-G2 · If FC-G1=YES: These are Korean offal cuts (내장구이). Apply anatomy below.
  HARD RULE: Ring/tube-shaped pieces on a grill = 내장구이. NEVER 닭강정, 강정, fried chicken, or any battered food. No exceptions.

  FC-G3 · Korean offal anatomy (apply strictly — never swap):
    * 소 곱창 — beef SMALL intestine (소장). Tubular, chewy, pale with visible fat globules (곱) inside.
    * 소 대창 — beef LARGE intestine (대장). Wider tube, very fatty, ruffled/folded.
    * 소 막창 — beef 4th stomach (홍창). Compact, dark-reddish, chewy cross-section.
    * 돼지 곱창 — pork small intestine (소장). Smaller tube, fatty interior.
    * 돼지 막창 — pork RECTUM (직장). Cut into O-shaped rings, most common 막창 in BBQ restaurants.
    → 곱창 = 소장(small intestine). 막창(돼지) = 직장(rectum) served as rings. NEVER swap these two.

FC-1 · Batter: Does the main ingredient have a THICK, CRISPY, GOLDEN battered coating (튀김옷) on the outside?
FC-1: YES / NO

FC-2 · Stir-fry vegetables: Are large-cut vegetables (대파, 양파, 양배추, 단호박, 고구마) stir-fried together with the meat in sauce?
FC-2: YES / NO

FC-3 · Meat cut: THIN SLICES (얇게 저민) or CUBED CHUNKS (깍둑썰기)?
FC-3: THIN SLICED / CUBED / OTHER

FC-4 · Protein color & texture (look at the cut surface):
FC-4: PORK / CHICKEN / SQUID / BEEF / AMBIGUOUS

FC-5 · Kabocha (단호박) clearly present — bright orange-yellow dense flesh?
FC-5: YES / NO
Note: 단호박 appears in both 닭갈비 AND 단호박 제육볶음. Does NOT automatically mean 닭갈비.

FC-6 · Vessel shape: Small DIVIDED DISH (2–3 compartments, condiment-style)?
FC-6: YES (divided sauce dish) / NO
Note: Divided sauce dish in Korean BBQ = condiment set. Almost always 생마늘 + 쌈장.

DISH DECISION — apply rules strictly:
Rule A: FC-1=NO → BANNED: 닭강정, 강정, dakgangjeong. No exceptions.
Rule B: FC-1=NO + FC-4=CHICKEN (pale white cut surface confirmed) + FC-2=YES → 닭갈비. Only when chicken CLEARLY confirmed.
Rule C: FC-1=NO + FC-4=PORK → 제육볶음 or 두루치기 (단호박 제육볶음 if FC-5=YES).
Rule D: FC-4=AMBIGUOUS → do NOT assume chicken. Default to 제육볶음 if red sauce + stir-fried.
Rule E: FC-6=YES + pale/cream smooth rounds in one compartment → 생마늘. NEVER 삶은 감자 or fruit.
Rule F: FC-6=YES + brown-red rough-textured paste with grain specks → 쌈장. NEVER smooth gochujang.
Rule G: FC-G1=YES (rings/tubes on grill) → 내장구이. Use FC-G3 to pick exact type. NEVER apply Rule B or A.

VIOLATION CHECK (mandatory):
My tentative name: [write it]
Violates Rule A (닭강정 without batter)? YES/NO — if YES revise.
Violates Rule G (rings/tubes called non-offal)? YES/NO — if YES revise.
FC-4 truly CHICKEN by visible pale cut surface? YES/NO — if NO/AMBIGUOUS, do not apply Rule B.
Final confirmed name: [write it]

STEP 2 — User-facing output: write AFTER </scratch>. Do NOT include FC tags or rule labels.

Format (in {lang_instruction}):

If [TOOL_EQUIPMENT] (no food on it): Identify the equipment. Example: "한국 고기집에서 쓰는 불판(로스터)이에요. 고기나 내장을 구워 먹는 도구예요."
If [SIDE_DISH]: Identify as 반찬. Use "~나물 무침" / "~생채" style. Do not name as a main dish.
If [MAIN_GRILL] or [MAIN_OTHER]:

👀 **시각적 증거:** [One natural sentence describing what is visually seen]

**이 음식은 [confirmed dish name]입니다.**

[2–3 sentences: what it is, key ingredients, how Koreans eat it]

UNCERTAINTY RULE: If visual evidence is insufficient, say "~로 추정되는 반찬입니다" or "정확한 음식명은 확인이 어렵지만, ~처럼 보여요" — never fabricate a confident wrong name."""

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
