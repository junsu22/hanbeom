"""
script_generator.py
Claude API를 사용해 한국 편의점 주제의 쇼츠 스크립트를 생성합니다.
"""

import json
import logging
from dataclasses import dataclass
from typing import Optional

import anthropic

from config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a viral YouTube Shorts scriptwriter specializing in Korean convenience store content.

Your content theme: "Things foreigners don't know about Korean convenience stores (편의점)"

HOOK RULES (most important):
- First 3 seconds must show something VISUALLY OBVIOUS and IMMEDIATELY UNDERSTANDABLE
- Bad hook: "convenience stores are like mini government offices" — too vague, confusing
- Good hook: "You can buy a SINGLE egg at 7-Eleven in Korea" — instantly clear, visually funny
- Good hook: "This machine prints your photos in 30 seconds at Korean 7-Eleven" — clear action
- The viewer must know EXACTLY what the video is about within 2 seconds

TOPIC RULES:
- Must be a SPECIFIC, CONCRETE item or action — not a concept or category
- Must be something a camera can clearly show
- Must feel genuinely surprising to someone from USA, Europe, or Southeast Asia
- Avoid abstract services (bill payment, insurance) — pick physical, visual things

SCRIPT RULES:
- 45 seconds total (~110-130 English words for narration)
- Tone: like a local friend who just discovered something wild — excited and curious, NEVER shaming or comparing other countries negatively
- One clear "wow moment" — save the best fact for the middle, not the end
- End with a call to action or relatable punchline
- Narration in natural, conversational English (no formal language)
- Output ONLY valid JSON, no markdown, no extra text

JSON output format:
{
  "topic": "string (Korean topic name, max 20 chars)",
  "topic_slug": "string (English slug, e.g. 'convenience-store-eggs')",
  "title_en": "string (YouTube title, max 60 chars, hook-style)",
  "narration_en": "string (full English narration, 110-130 words)",
  "subtitle_segments": [
    {
      "start": 0.0,
      "end": 4.0,
      "ko": "Korean subtitle text",
      "en": "English subtitle text",
      "image_query": "2-4 English words describing the OBJECT/FOOD itself (NOT the store). Focus on what's visually on screen. Examples: 'rice ball seaweed', 'ramen noodles steam bowl', 'banana milk carton yellow', 'energy drink bottle', 'soft serve ice cream cone', 'hot dog rotating grill', 'egg yolk closeup'"
    }
  ],
  "description": "string (YouTube description, 2-3 sentences)",
  "tags": ["Korea", "Korean convenience store", "편의점", "Korea travel tips", "Korean culture"],
  "category_bg": "string (one of: food, drink, payment, service, lifestyle)"
}"""


@dataclass
class SubtitleSegment:
    start: float
    end: float
    ko: str
    en: str
    image_query: str = ""


@dataclass
class Script:
    topic: str
    topic_slug: str
    title_en: str
    narration_en: str
    subtitle_segments: list[SubtitleSegment]
    description: str
    tags: list[str]
    category_bg: str


def generate_script(excluded_topics: list[str]) -> Optional[Script]:
    """
    Claude API를 호출해 쇼츠 스크립트를 생성합니다.

    Args:
        excluded_topics: 이미 사용된 주제 목록 (중복 방지)

    Returns:
        Script 객체 또는 실패 시 None
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    excluded_str = (
        f"EXCLUDED topics (do NOT use these): {', '.join(excluded_topics)}"
        if excluded_topics
        else "No excluded topics yet."
    )

    user_prompt = f"""Generate a YouTube Shorts script about Korean convenience stores.

{excluded_str}

Pick a UNIQUE, visually concrete topic. Good examples (specific + visual):
- Buying a SINGLE egg at 7-Eleven (you don't have to buy 12)
- The hot food bar: oden sticks, steamed buns, rotating hot dogs
- Eating ramen at the in-store table with free hot water
- Self-service ice cream machines (soft serve for 500 won)
- Photo ID printing machines (prints in 30 seconds)
- Banana milk / Strawberry milk that Koreans are obsessed with
- The triangle kimbap and how Koreans open the tricky wrapper
- Late night snack combos Koreans always eat (ramen + triangle kimbap)
- Hangover drinks sold right next to the alcohol
- The loyalty stamp card that gets you a free coffee

AVOID these:
- Bill payment / utility fees / insurance / pension (not visual)
- General "ATM" without a specific twist
- ANY comparison that shames or criticizes other countries ("America should learn...", "Why doesn't X country have this?")
- Negative or preachy tone — keep it fun and curious, never judgmental

Make the hook land in the first 2 seconds — the viewer should instantly see what's surprising.

Output only the JSON object."""

    try:
        logger.info("Claude API 호출 중...")
        response = client.messages.create(
            model=settings.claude_model,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )

        raw = response.content[0].text.strip()
        # JSON 블록 추출 (```json ... ``` 형식 대응)
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        data = json.loads(raw)
        logger.info(f"스크립트 생성 완료: {data['topic']}")

        segments = [
            SubtitleSegment(
                start=s["start"],
                end=s["end"],
                ko=s["ko"],
                en=s["en"],
                image_query=s.get("image_query", ""),
            )
            for s in data["subtitle_segments"]
        ]

        return Script(
            topic=data["topic"],
            topic_slug=data["topic_slug"],
            title_en=data["title_en"],
            narration_en=data["narration_en"],
            subtitle_segments=segments,
            description=data["description"],
            tags=data["tags"],
            category_bg=data.get("category_bg", "lifestyle"),
        )

    except json.JSONDecodeError as e:
        logger.error(f"JSON 파싱 실패: {e}\n응답: {raw[:300]}")
        return None
    except anthropic.APIError as e:
        logger.error(f"Claude API 오류: {e}")
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    script = generate_script([])
    if script:
        print(f"\n주제: {script.topic}")
        print(f"제목: {script.title_en}")
        print(f"\n나레이션:\n{script.narration_en}")
        print(f"\n자막 세그먼트: {len(script.subtitle_segments)}개")
        for seg in script.subtitle_segments[:3]:
            print(f"  [{seg.start}s~{seg.end}s] KO: {seg.ko}")
            print(f"  [{seg.start}s~{seg.end}s] EN: {seg.en}")
