#!/usr/bin/env python3
"""
한범이 다국어 품질 평가 — LLM-as-Judge
Usage: python eval_multilingual.py
요구사항: ANTHROPIC_API_KEY 환경변수
"""

import asyncio
import json
import os
from dataclasses import dataclass
from datetime import datetime

import sys

import anthropic
import httpx

# Windows cp949 터미널 대응
if sys.stdout.encoding and sys.stdout.encoding.lower() in ("cp949", "cp1252", "mbcs"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = os.getenv("HANBEOM_URL", "https://hanbeom.up.railway.app")
COMPANY_CODE = "hanbeom"

TEST_CASES = [
    # English
    {"lang": "en", "lang_name": "English", "question": "How do I use a T-money card on the Seoul subway?"},
    {"lang": "en", "lang_name": "English", "question": "What are the must-eat street foods in Myeongdong?"},
    {"lang": "en", "lang_name": "English", "question": "How can I get a Korean SIM card as a tourist?"},
    {"lang": "en", "lang_name": "English", "question": "Is tipping expected at restaurants in Korea?"},
    {"lang": "en", "lang_name": "English", "question": "What are the best things to do in Hongdae at night?"},
    # Japanese
    {"lang": "ja", "lang_name": "Japanese", "question": "ソウルの地下鉄でTマネーカードはどうやって使いますか？"},
    {"lang": "ja", "lang_name": "Japanese", "question": "明洞で必ず食べたいストリートフードを教えてください"},
    {"lang": "ja", "lang_name": "Japanese", "question": "観光客として韓国のSIMカードはどこで買えますか？"},
    {"lang": "ja", "lang_name": "Japanese", "question": "韓国のレストランではチップは必要ですか？"},
    {"lang": "ja", "lang_name": "Japanese", "question": "弘大周辺のおすすめスポットを教えてください"},
    # Chinese
    {"lang": "zh", "lang_name": "Chinese", "question": "在首尔地铁怎么使用T-money卡？"},
    {"lang": "zh", "lang_name": "Chinese", "question": "明洞有哪些必吃的街头小吃？"},
    {"lang": "zh", "lang_name": "Chinese", "question": "游客在韩国怎么买SIM卡？"},
    {"lang": "zh", "lang_name": "Chinese", "question": "在韩国餐厅需要给小费吗？"},
    {"lang": "zh", "lang_name": "Chinese", "question": "弘大附近有什么好玩的地方？"},
    # Thai
    {"lang": "th", "lang_name": "Thai", "question": "วิธีใช้บัตร T-money ในรถไฟใต้ดินโซลทำอย่างไร?"},
    {"lang": "th", "lang_name": "Thai", "question": "ที่เมียงดงมีอาหารข้างทางอะไรที่ต้องลองบ้าง?"},
    {"lang": "th", "lang_name": "Thai", "question": "นักท่องเที่ยวสามารถซื้อซิมการ์ดเกาหลีได้ที่ไหน?"},
    {"lang": "th", "lang_name": "Thai", "question": "ร้านอาหารเกาหลีต้องให้ทิปไหม?"},
    {"lang": "th", "lang_name": "Thai", "question": "แนะนำสถานที่น่าเที่ยวแถวฮงแดหน่อยได้ไหม?"},
    # Vietnamese
    {"lang": "vi", "lang_name": "Vietnamese", "question": "Làm thế nào để sử dụng thẻ T-money trên tàu điện ngầm Seoul?"},
    {"lang": "vi", "lang_name": "Vietnamese", "question": "Ở Myeongdong nên ăn thức ăn đường phố gì?"},
    {"lang": "vi", "lang_name": "Vietnamese", "question": "Khách du lịch có thể mua SIM card Hàn Quốc ở đâu?"},
    {"lang": "vi", "lang_name": "Vietnamese", "question": "Ở nhà hàng Hàn Quốc có cần để lại tiền tip không?"},
    {"lang": "vi", "lang_name": "Vietnamese", "question": "Khu Hongdae có những điểm vui chơi nào thú vị?"},
]

JUDGE_PROMPT = """You are evaluating "Hanbeom", an AI assistant that helps foreigners in Korea.

Language being evaluated: {lang_name}
User question: {question}
AI response: {answer}

Score on three dimensions (1–5 each):

ACCURACY — Is the Korea-related information factually correct?
  5=fully accurate  3=mostly correct, minor errors  1=wrong or misleading

FLUENCY — Is the response natural and idiomatic in {lang_name}?
  5=native-level  3=understandable but slightly awkward  1=unnatural or broken

USEFULNESS — Does it actually help the user solve their problem?
  5=highly helpful, actionable  3=somewhat helpful  1=vague or unhelpful

Return JSON only (no other text):
{{"accuracy": <1-5>, "fluency": <1-5>, "usefulness": <1-5>, "issues": "<brief note or 'none'>", "summary": "<one-line verdict>"}}"""


@dataclass
class Result:
    lang: str
    lang_name: str
    question: str
    answer: str = ""
    accuracy: int = 0
    fluency: int = 0
    usefulness: int = 0
    issues: str = ""
    summary: str = ""
    error: str = ""

    @property
    def avg(self) -> float:
        if self.error:
            return 0.0
        return (self.accuracy + self.fluency + self.usefulness) / 3


async def call_hanbeom(client: httpx.AsyncClient, case: dict, delay: float = 0.0) -> str:
    if delay:
        await asyncio.sleep(delay)
    try:
        resp = await client.post(
            f"{BASE_URL}/chat",
            json={
                "question": case["question"],
                "company_code": COMPANY_CODE,
                "language": case["lang"],
                "conversation_history": [],
            },
            timeout=30.0,
        )
        resp.raise_for_status()
        return resp.json().get("answer", "")
    except Exception as e:
        return f"API_ERROR: {e}"


def judge_response(client_a: anthropic.Anthropic, case: dict, answer: str) -> dict:
    prompt = JUDGE_PROMPT.format(
        lang_name=case["lang_name"],
        question=case["question"],
        answer=answer,
    )
    try:
        msg = client_a.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=256,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = msg.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
    except Exception as e:
        return {"error": str(e)}


async def run():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        print("❌ ANTHROPIC_API_KEY 환경변수를 설정해주세요.")
        return

    client_a = anthropic.Anthropic(api_key=api_key)
    results: list[Result] = []
    total = len(TEST_CASES)

    print(f"\n🔍 한범이 다국어 품질 평가 ({total}개 질문)")
    print(f"📡 {BASE_URL}")
    print("=" * 65)

    async with httpx.AsyncClient() as http:
        for i, case in enumerate(TEST_CASES, 1):
            print(f"[{i:02d}/{total}] {case['lang_name']:10s} | {case['question'][:40]}...")
            delay = 3.0 if case["lang"] == "vi" else 0.0
            answer = await call_hanbeom(http, case, delay=delay)
            r = Result(lang=case["lang"], lang_name=case["lang_name"],
                       question=case["question"], answer=answer)

            if answer.startswith("API_ERROR:"):
                r.error = answer
                print(f"          ❌ {answer}")
            else:
                verdict = judge_response(client_a, case, answer)
                if "error" in verdict:
                    r.error = verdict["error"]
                    print(f"          ⚠️  Judge 오류: {verdict['error']}")
                else:
                    r.accuracy   = verdict.get("accuracy", 0)
                    r.fluency    = verdict.get("fluency", 0)
                    r.usefulness = verdict.get("usefulness", 0)
                    r.issues     = verdict.get("issues", "")
                    r.summary    = verdict.get("summary", "")
                    icon = "✅" if r.avg >= 4.0 else "⚠️ " if r.avg >= 3.0 else "❌"
                    print(f"          {icon} Acc:{r.accuracy} Flu:{r.fluency} Use:{r.usefulness}  {r.summary}")

            results.append(r)

    # 언어별 요약
    print("\n" + "=" * 65)
    print("📊 언어별 평균 (5점 만점)")
    print("=" * 65)

    lang_groups: dict[str, list[Result]] = {}
    for r in results:
        lang_groups.setdefault(r.lang_name, []).append(r)

    all_avgs: list[float] = []
    for lang_name, group in lang_groups.items():
        valid = [r for r in group if not r.error]
        if not valid:
            print(f"  {lang_name:12s}: 전체 실패")
            continue
        acc = sum(r.accuracy   for r in valid) / len(valid)
        flu = sum(r.fluency    for r in valid) / len(valid)
        use = sum(r.usefulness for r in valid) / len(valid)
        avg = (acc + flu + use) / 3
        all_avgs.append(avg)
        bar = "█" * round(avg) + "░" * (5 - round(avg))
        print(f"  {lang_name:12s}: [{bar}] {avg:.2f}  Acc:{acc:.1f} Flu:{flu:.1f} Use:{use:.1f}")

    if all_avgs:
        total_avg = sum(all_avgs) / len(all_avgs)
        print(f"\n  {'전체 평균':12s}: {total_avg:.2f}/5.00")

    # 주요 이슈 출력
    print("\n⚠️  주요 이슈 목록:")
    issues_found = [r for r in results if r.issues and r.issues.lower() not in ("none", "") and not r.error]
    if issues_found:
        for r in issues_found:
            print(f"  [{r.lang_name:10s}] {r.question[:35]:35s} → {r.issues}")
    else:
        print("  이슈 없음")

    # JSON 저장
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = f"eval_multilingual_{ts}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(
            [{
                "lang": r.lang, "lang_name": r.lang_name,
                "question": r.question, "answer": r.answer,
                "accuracy": r.accuracy, "fluency": r.fluency,
                "usefulness": r.usefulness, "avg": round(r.avg, 2),
                "issues": r.issues, "summary": r.summary, "error": r.error,
            } for r in results],
            f, ensure_ascii=False, indent=2,
        )
    print(f"\n💾 결과 저장 완료: {out}\n")


if __name__ == "__main__":
    asyncio.run(run())
