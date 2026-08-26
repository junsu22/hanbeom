"""
HanBeom — 다국어 타겟 평가 (JA / ZH / TH / EN / VI)
"""
import asyncio
import sys
import time
import json
from datetime import datetime
import httpx

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_URL = "https://hanbeom.kr"
COMPANY_CODE = "hanbeom"
TIMEOUT = 35.0

# ── 언어 감지 헬퍼 ──────────────────────────────────────────────────────
def _is_en(r: str) -> bool:
    """알파벳 문자 중 ASCII 비율 70% 이상 = 영어 응답"""
    alpha = [c for c in r if c.isalpha()]
    if not alpha:
        return False
    return sum(1 for c in alpha if ord(c) < 128) / len(alpha) > 0.70

def _is_vi(r: str) -> bool:
    """베트남어 고유 발음 부호 또는 đ 포함 = 베트남어 응답"""
    return any(c in "đĐắặầấẩẫậềếệờớợừứựỳỵơưÔôƠơƯư" for c in r)

# ── 테스트케이스 ──────────────────────────────────────────────────────
TESTS = [
    # ─ 일본어 (JA) ─────────────────────────────────────────────────────
    {
        "lang": "ja", "label": "팁 문화",
        "question": "韓国のレストランでチップは必要ですか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["チップ", "不要", "チップなし", "必要"],
    },
    {
        "lang": "ja", "label": "T-money 카드",
        "question": "T-moneyカードとは何ですか？どこで買えますか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["T-money", "Tマネー", "交通", "コンビニ", "購入"],
    },
    {
        "lang": "ja", "label": "인천공항 → 서울 이동",
        "question": "仁川空港からソウル市内への行き方を教えてください",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["電車", "鉄道", "バス", "タクシー", "AREX", "空港鉄道"],
    },
    {
        "lang": "ja", "label": "비자 (일본 → 한국)",
        "question": "日本人は韓国にビザなしで行けますか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["ビザ", "不要", "90日", "査証"],
    },
    {
        "lang": "ja", "label": "한국 음식 추천",
        "question": "韓国で絶対食べるべき料理は何ですか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["チキン", "サムギョプサル", "ビビンバ", "キムチ", "トッポッキ", "料理"],
    },
    {
        "lang": "ja", "label": "환전",
        "question": "韓国ウォンへの両替はどこでするのがお得ですか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["両替", "明洞", "空港", "レート", "銀行"],
    },
    {
        "lang": "ja", "label": "편의점 문화",
        "question": "韓国のコンビニは日本と何が違いますか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["コンビニ", "GS25", "CU", "セブン", "ファミリーマート", "イートイン"],
    },
    {
        "lang": "ja", "label": "지하철 이용법",
        "question": "ソウルの地下鉄はどうやって乗ればいいですか？",
        "lang_check": lambda r: any("぀" <= c <= "ヿ" for c in r),
        "keywords": ["地下鉄", "T-money", "カード", "路線", "乗り換え"],
    },

    # ─ 중국어 (ZH) ─────────────────────────────────────────────────────
    {
        "lang": "zh", "label": "팁 문화",
        "question": "韩国餐厅需要给小费吗？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["小费", "不需要", "不用", "韩国"],
    },
    {
        "lang": "zh", "label": "알리페이·위챗페이 사용 가능?",
        "question": "在韩国可以用支付宝或微信支付吗？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["支付宝", "微信", "可以", "部分", "信用卡", "现金"],
    },
    {
        "lang": "zh", "label": "T-money 카드",
        "question": "T-money卡是什么？在哪里可以买到？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["T-money", "交通卡", "便利店", "地铁", "公交"],
    },
    {
        "lang": "zh", "label": "인천공항 → 서울 이동",
        "question": "从仁川机场到首尔市区怎么去最方便？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["机场铁路", "地铁", "大巴", "出租车", "AREX"],
    },
    {
        "lang": "zh", "label": "비자 (중국 → 한국)",
        "question": "中国人去韩国需要签证吗？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["签证", "需要", "申请", "K-ETA", "落地签"],
    },
    {
        "lang": "zh", "label": "한국 음식 추천",
        "question": "去韩国必须要吃的食物有哪些？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["炸鸡", "五花肉", "泡菜", "石锅拌饭", "年糕", "美食"],
    },
    {
        "lang": "zh", "label": "환전",
        "question": "在韩国哪里换钱最划算？",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["换钱", "明洞", "机场", "汇率", "银行"],
    },
    {
        "lang": "zh", "label": "자기소개 처리 (chitchat)",
        "question": "我是中国人，第一次来韩国",
        "lang_check": lambda r: any("一" <= c <= "鿿" for c in r),
        "keywords": ["欢迎", "韩国", "随时", "问我", "帮助"],
    },

    # ─ 태국어 (TH) ─────────────────────────────────────────────────────
    {
        "lang": "th", "label": "팁 문화",
        "question": "ร้านอาหารในเกาหลีต้องทิปไหม?",
        "lang_check": lambda r: any("ก" <= c <= "๛" for c in r),
        "keywords": ["ทิป", "ไม่", "เกาหลี"],
    },
    {
        "lang": "th", "label": "T-money 카드",
        "question": "บัตร T-money คืออะไร ซื้อได้ที่ไหน?",
        "lang_check": lambda r: any("ก" <= c <= "๛" for c in r),
        "keywords": ["T-money", "บัตร", "รถไฟ", "ซื้อ"],
    },
    {
        "lang": "th", "label": "비자",
        "question": "คนไทยไปเกาหลีต้องทำวีซ่าไหม?",
        "lang_check": lambda r: any("ก" <= c <= "๛" for c in r),
        "keywords": ["วีซ่า", "ไม่ต้อง", "เกาหลี", "K-ETA"],
    },

    # ─ 영어 (EN) ──────────────────────────────────────────────────────
    {
        "lang": "en", "label": "팁 문화",
        "question": "Do I need to tip at restaurants in Korea?",
        "lang_check": _is_en,
        "keywords": ["tip", "no tipping", "tipping", "service"],
    },
    {
        "lang": "en", "label": "T-money 카드",
        "question": "What is a T-money card and where can I buy one?",
        "lang_check": _is_en,
        "keywords": ["T-money", "subway", "bus", "convenience", "card", "transit"],
    },
    {
        "lang": "en", "label": "인천공항 → 서울 이동",
        "question": "How do I get from Incheon Airport to Seoul city center?",
        "lang_check": _is_en,
        "keywords": ["AREX", "train", "bus", "express", "airport", "transit"],
    },
    {
        "lang": "en", "label": "비자",
        "question": "Do I need a visa to visit South Korea?",
        "lang_check": _is_en,
        "keywords": ["visa", "K-ETA", "90", "days", "entry"],
    },
    {
        "lang": "en", "label": "한국 음식 추천",
        "question": "What Korean food should I definitely try?",
        "lang_check": _is_en,
        "keywords": ["chicken", "bibimbap", "kimchi", "tteokbokki", "BBQ", "Korean", "food"],
    },
    {
        "lang": "en", "label": "환전",
        "question": "Where is the best place to exchange money in Korea?",
        "lang_check": _is_en,
        "keywords": ["Myeongdong", "exchange", "airport", "rate", "won", "bank"],
    },
    {
        "lang": "en", "label": "지하철 이용법",
        "question": "How do I use the Seoul subway system?",
        "lang_check": _is_en,
        "keywords": ["subway", "T-money", "line", "transfer", "card", "station"],
    },

    # ─ 베트남어 (VI) ──────────────────────────────────────────────────
    {
        "lang": "vi", "label": "팁 문화",
        "question": "Ở Hàn Quốc có cần tiền tip không?",
        "lang_check": _is_vi,
        "keywords": ["tip", "không", "Hàn Quốc", "cần"],
    },
    {
        "lang": "vi", "label": "T-money 카드",
        "question": "Thẻ T-money là gì và mua ở đâu?",
        "lang_check": _is_vi,
        "keywords": ["T-money", "thẻ", "tàu", "xe", "mua"],
    },
    {
        "lang": "vi", "label": "인천공항 → 서울 이동",
        "question": "Từ sân bay Incheon đến Seoul đi bằng gì?",
        "lang_check": _is_vi,
        "keywords": ["AREX", "tàu", "xe buýt", "sân bay", "taxi"],
    },
    {
        "lang": "vi", "label": "비자 (베트남 → 한국)",
        "question": "Người Việt Nam đến Hàn Quốc có cần visa không?",
        "lang_check": _is_vi,
        "keywords": ["visa", "Hàn Quốc", "K-ETA", "cần"],
    },
    {
        "lang": "vi", "label": "한국 음식 추천",
        "question": "Ở Hàn Quốc nên ăn gì?",
        "lang_check": _is_vi,
        "keywords": ["gà", "thịt", "kimchi", "ăn", "Hàn Quốc", "món"],
    },
    {
        "lang": "vi", "label": "환전",
        "question": "Đổi tiền Won ở đâu thì tốt nhất?",
        "lang_check": _is_vi,
        "keywords": ["đổi tiền", "Won", "tỷ giá", "ngân hàng", "sân bay"],
    },
]

LANG_ORDER = ["ja", "zh", "th", "en", "vi"]
LANG_HEADERS = {
    "ja": "🇯🇵 일본어",
    "zh": "🇨🇳 중국어",
    "th": "🇹🇭 태국어",
    "en": "🇺🇸 영어",
    "vi": "🇻🇳 베트남어",
}
LANG_EMOJI = {
    "ja": "🇯🇵", "zh": "🇨🇳", "th": "🇹🇭", "en": "🇺🇸", "vi": "🇻🇳",
}


async def call_chat(client: httpx.AsyncClient, question: str, language: str) -> tuple[str, float]:
    payload = {
        "question": question,
        "company_code": COMPANY_CODE,
        "language": language,
        "conversation_history": [],
    }
    start = time.perf_counter()
    try:
        resp = await client.post(f"{BASE_URL}/chat", json=payload, timeout=TIMEOUT)
        elapsed = (time.perf_counter() - start) * 1000
        if resp.status_code == 200:
            return resp.json().get("answer", ""), elapsed
        return f"[ERROR {resp.status_code}]", elapsed
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        return f"[EXCEPTION: {e}]", elapsed


async def main():
    print("🐯 HanBeom 다국어 평가 (JA/ZH/TH/EN/VI)")
    print(f"   대상: {BASE_URL}\n")

    results = {lang: [] for lang in LANG_ORDER}

    async with httpx.AsyncClient() as client:
        try:
            r = await client.get(BASE_URL, timeout=5.0)
            print(f"서버 상태: {r.status_code}\n")
        except Exception as e:
            print(f"⚠️ 서버 연결 실패: {e}")
            return

        current_lang = None
        for t in TESTS:
            if t["lang"] != current_lang:
                current_lang = t["lang"]
                print(f"\n{LANG_HEADERS[current_lang]}")
                print("─" * 50)

            answer, ms = await call_chat(client, t["question"], t["lang"])
            is_error = answer.startswith("[ERROR") or answer.startswith("[EXCEPTION")

            lang_ok = t["lang_check"](answer) if not is_error else False
            content_ok = any(kw.lower() in answer.lower() for kw in t["keywords"]) if not is_error else False
            passed = lang_ok and content_ok

            status = "✅" if passed else ("⚠️" if lang_ok and not content_ok else "❌")
            print(f"  {status} [{t['label']}] {ms:.0f}ms")
            if not passed and not is_error:
                if not lang_ok:
                    print(f"     → 언어 오류: {answer[:80]}...")
                elif not content_ok:
                    print(f"     → 키워드 없음: **{answer[:100]}**")
            elif is_error:
                print(f"     → {answer}")

            results[t["lang"]].append({
                "lang": t["lang"], "label": t["label"],
                "passed": passed, "lang_ok": lang_ok, "content_ok": content_ok,
                "latency_ms": round(ms), "answer_preview": answer[:120],
            })

    # 요약
    print("\n" + "=" * 55)
    print("📋 결과 요약")
    print("=" * 55)
    total_pass = 0
    total_cases = 0
    for lang in LANG_ORDER:
        rows = results[lang]
        if not rows:
            continue
        p = sum(1 for r in rows if r["passed"])
        total_pass += p
        total_cases += len(rows)
        lang_p = sum(1 for r in rows if r["lang_ok"])
        cont_p = sum(1 for r in rows if r["content_ok"])
        print(f"  {LANG_EMOJI[lang]}  {lang.upper()}  {p}/{len(rows)} 통과  "
              f"(언어감지 {lang_p}/{len(rows)}  내용 {cont_p}/{len(rows)})")

    pct = round(total_pass / total_cases * 100) if total_cases else 0
    print(f"\n  전체: {total_pass}/{total_cases} = {pct}%")
    print("=" * 55)

    all_results = [r for lang in LANG_ORDER for r in results[lang]]
    out = {
        "measured_at": datetime.now().isoformat(),
        "summary": {lang: {
            "passed": sum(1 for r in results[lang] if r["passed"]),
            "total": len(results[lang]),
            "pct": round(sum(1 for r in results[lang] if r["passed"]) / len(results[lang]) * 100) if results[lang] else 0,
        } for lang in LANG_ORDER},
        "details": all_results,
    }
    fname = f"eval_multilingual_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(fname, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"\n💾 결과 저장: {fname}")


if __name__ == "__main__":
    asyncio.run(main())
