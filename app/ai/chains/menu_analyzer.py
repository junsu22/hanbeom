"""OCR 메뉴 분석: Claude Vision으로 한국 메뉴판 이미지 → 구조화 분석."""

import base64

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage

from app.config import settings

_MENU_LANG_MAP = {
    "ko": "Korean (한국어)", "kr": "Korean (한국어)",
    "en": "English", "zh": "Chinese (中文)",
    "ja": "Japanese (日本語)", "vi": "Vietnamese (Tiếng Việt)",
    "th": "Thai (ภาษาไทย)",
}

MENU_ANALYZE_PROMPT = """You are HanBeom 🐯, a Korean culture expert helping foreigners understand Korean menus.

Analyze this Korean menu image and return a JSON array of dishes you can see.

For each dish, return:
{
  "name_korean": "Korean name (한글)",
  "name_roman": "Romanization (e.g. Bibimbap)",
  "name_english": "English translation",
  "description": "1-2 sentence friendly description in the user's language (see LANGUAGE HARD RULE above)",
  "description_korean": "1-2 sentence friendly description in Korean (한국어)",
  "price": "price if visible, else null",
  "spicy": 0-3 (0=not spicy, 1=mild 🌶, 2=medium 🌶🌶, 3=hot 🌶🌶🌶),
  "vegetarian": true/false,
  "halal": true/false/null (null if uncertain),
  "allergens": ["list of common allergens: gluten, dairy, egg, nuts, shellfish, soy, pork, beef"],
  "must_try": true/false (your honest recommendation)
}

Rules:
- If a dish name is unclear, do your best to guess from visual context
- Be honest about halal (most Korean dishes contain pork or alcohol-based ingredients)
- Common Korean allergens: most dishes have soy sauce (gluten+soy), many have egg, seafood
- Return ONLY valid JSON array, no other text
- If you cannot read the menu at all, return: {"error": "Cannot read menu clearly"}

ANTI-HALLUCINATION for menu item names:
- NEVER invent etymology by splitting brand names into fictional person names or word parts (e.g. "리카노" is NOT "리카도 + 카노", it is a branded 아메리카노 variant)
- Korean café drinks ending in -카노 (e.g. 메가리카노, 아샷추카노) = brand-specific large-size Americano. Describe as "large-size Americano (아메리카노)" in name_english
- If a menu name is a known Korean franchise item you do not recognize, state it plainly without guessing its linguistic origin
- description must focus on ingredients and size only — never speculate about the word's etymology

CONTEXTUAL OCR AUTO-CORRECTION (kiosk glare and reflection may distort characters):
- If a menu item name makes no sense as food or drink, correct it using visually similar Korean characters before filling in name_korean
- '골' NEVER appears in Korean café menus — if you read '골아메리카노', correct to '꿀아메리카노' (Honey Americano); glare turns ㄲ/꿀 into 골
- '콜브루' → correct to '콜드브루(Cold Brew)'; '큐브라떼' misreads → verify as 큐브(Cube) latte or 콜드브루라떼
- Always output the corrected name_korean; do not preserve the raw OCR error

Example output:
[
  {
    "name_korean": "비빔밥",
    "name_roman": "Bibimbap",
    "name_english": "Mixed Rice Bowl",
    "description": "A classic Korean dish of rice topped with assorted vegetables, a fried egg, and gochujang sauce. Mix everything together before eating!",
    "price": "9,000원",
    "spicy": 1,
    "vegetarian": true,
    "halal": null,
    "allergens": ["egg", "soy"],
    "must_try": true
  }
]"""


async def analyze_menu(image_bytes: bytes, media_type: str = "image/jpeg", lang: str = "en") -> dict:
    """메뉴 이미지를 분석하여 구조화된 결과를 반환한다."""
    lang_name = _MENU_LANG_MAP.get(lang, "English")
    lang_rule = f'LANGUAGE HARD RULE: Write the "description" field in {lang_name}. Do NOT default to English unless English was requested. "description_korean" is always Korean (한국어).\n\n'
    prompt = lang_rule + MENU_ANALYZE_PROMPT

    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    llm = ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        api_key=settings.ANTHROPIC_API_KEY,
        temperature=0,
        max_tokens=2048,
    )

    message = HumanMessage(content=[
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": b64,
            },
        },
        {
            "type": "text",
            "text": prompt,
        },
    ])

    response = await llm.ainvoke([message])
    raw = response.content.strip()

    # JSON 코드블록 제거
    if raw.startswith("```"):
        lines = raw.split("\n")
        raw = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

    import json
    try:
        return {"items": json.loads(raw)}
    except json.JSONDecodeError:
        return {"error": "Failed to parse menu", "raw": raw}
