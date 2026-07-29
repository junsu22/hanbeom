"""
드로어 질문 E2E 테스트 — 4-dimension 평가

Usage:
    python scripts/e2e_drawer.py
    python scripts/e2e_drawer.py --out report.html --delay 1.5
"""
import os
import re
import sys
import time
import json
import argparse
import datetime
import httpx
import yaml
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "https://hanbeom.kr"
CHAT_URL = f"{BASE_URL}/chat"

_ADMIN_KEY = os.getenv("ADMIN_API_KEY", "")


# ── YAML 가격 로드 ─────────────────────────────────────────────────────────────

def _load_prices() -> dict:
    try:
        path = Path(__file__).parent.parent / "data" / "prices.yaml"
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}

def _build_valid_ranges(prices_data: dict) -> list[tuple[int, int]]:
    """YAML의 모든 가격 값을 (min, max) 범위 목록으로 변환."""
    ranges = []
    def extract(obj, key=""):
        if key == "last_updated":
            return
        if isinstance(obj, int):
            ranges.append((obj, obj))
        elif isinstance(obj, str):
            nums = [int(n) for n in re.findall(r'\d+', obj.replace(',', ''))]
            if nums:
                ranges.append((min(nums), max(nums)))
        elif isinstance(obj, dict):
            for k, v in obj.items():
                extract(v, k)
        elif isinstance(obj, list):
            for v in obj:
                extract(v)
    extract(prices_data)
    return ranges

_PRICES = _load_prices()
_VALID_RANGES = _build_valid_ranges(_PRICES)
_LAST_UPDATED = _PRICES.get("metadata", {}).get("last_updated", "unknown")


def is_yaml_price(price: int, tolerance: int = 100) -> bool:
    """주어진 가격이 YAML 범위 내에 있는지 확인."""
    return any(lo - tolerance <= price <= hi + tolerance for lo, hi in _VALID_RANGES)


# ── 평가 상수 ──────────────────────────────────────────────────────────────────

NO_RESULT_KEYWORDS = [
    "찾지 못했습니다", "확인되지 않습니다",
    "등록된 문서에 없", "등록된 문서에서 찾을 수 없",
    "관련 내용이 없", "답변드리기 어렵", "정보가 없",
    "해당 내용을 찾을 수 없", "관련된 문서가 없", "답변을 드리기 어렵",
    "확인할 수 없", "문서에서 찾을 수 없", "관련 정보를 찾을 수 없",
    "등록되어 있지 않", "포함되어 있지 않", "내용이 없습니다",
    "아직 학습되지 않", "아직 등록된 문서에 없",
    "아직 그 정보는 없어요",
]

FORMAT_BUG_RE = re.compile(r'[가-힣다요\.\!][가-힣]{2,6}\s(약|보통|한|대부분|직원|상단|편의점|앉)')
SEASON_RE = re.compile(r'지금\s*(여름|겨울|봄|가을)이(라|니까|어서)')
# 얼마나/얼마 단독 제외 — 시간 질문("얼마나 걸려요")에도 매칭됨
PRICE_QUESTION_RE = re.compile(r'얼마예요|얼마에요|가격|요금|비용|원\?|값이|얼마 해|얼마야')
PRICE_MENTION_RE = re.compile(r'(\d[\d,]*)\s*원')


# ── 4-dimension 평가 ───────────────────────────────────────────────────────────

def evaluate(question: str, answer: str) -> dict:
    """
    Returns:
        scores: {rag, yaml, hallucination, no_result}  각 0/1 또는 None(해당없음)
        issues: 이슈 태그 목록
        ok: 모든 적용 항목 PASS 여부
    """
    issues = []
    scores = {}

    # 1. no_result — 정보 없으면 no_result 처리했는가
    #    (여기서는 "불필요한 no_result"를 FAIL로 봄)
    has_no_result = any(kw in answer for kw in NO_RESULT_KEYWORDS)
    scores["no_result"] = 0 if has_no_result else 1
    if has_no_result:
        issues.append("NO_RESULT")

    # 2. RAG — 설명이 포함되어 있는가 (충분한 길이 + 내용)
    scores["rag"] = 1 if len(answer) >= 80 else 0
    if len(answer) < 80:
        issues.append("TOO_SHORT")

    # 3. Hallucination — YAML에 없는 가격을 만들어내지 않았는가
    price_matches = PRICE_MENTION_RE.findall(answer)
    price_nums = []
    for p in price_matches:
        try:
            n = int(p.replace(",", ""))
            if n >= 500:  # 동전 단위(100, 500원) 이하는 제외
                price_nums.append(n)
        except ValueError:
            pass

    hallucinated = [p for p in price_nums if not is_yaml_price(p)]
    scores["hallucination"] = 0 if hallucinated else 1
    if hallucinated:
        sample = ", ".join(f"{p:,}원" for p in hallucinated[:3])
        issues.append(f"HALLUCINATION({sample})")

    # 4. YAML — 가격 질문에 YAML 가격을 사용했는가 (가격 질문에만 적용)
    is_price_q = bool(PRICE_QUESTION_RE.search(question))
    if is_price_q:
        yaml_used = any(is_yaml_price(p) for p in price_nums)
        scores["yaml"] = 1 if yaml_used else 0
        if not yaml_used:
            issues.append("YAML_PRICE_MISSING")
    else:
        scores["yaml"] = None  # 해당 없음

    # 추가 품질 체크 (점수에는 포함 안 함)
    if FORMAT_BUG_RE.search(answer):
        issues.append("FORMAT_BUG")
    if SEASON_RE.search(answer):
        issues.append("SEASON_MENTION")

    # ok = 모든 적용 점수가 1 (FORMAT_BUG는 정보용 — ok 판정에서 제외)
    applied = [v for v in scores.values() if v is not None]
    ok = all(v == 1 for v in applied) and "SEASON_MENTION" not in issues

    return {"scores": scores, "issues": issues, "ok": ok}


# ── 질문 추출 ──────────────────────────────────────────────────────────────────

def extract_ko_questions(html_path: str) -> list[str]:
    with open(html_path, "r", encoding="utf-8") as f:
        content = f.read()

    candidates = re.findall(r"'([^'\\\n]{5,80}\?)'", content)

    def is_pure_korean(s: str) -> bool:
        ko = len(re.findall(r"[가-힣]", s))
        thai = len(re.findall(r"[฀-๿]", s))
        chinese = len(re.findall(r"[一-鿿]", s))
        japanese = len(re.findall(r"[぀-ヿ]", s))
        return ko >= 3 and thai == 0 and chinese == 0 and japanese == 0

    return sorted(set(q for q in candidates if is_pure_korean(q)))


# ── API 호출 ───────────────────────────────────────────────────────────────────

def run_question(question: str) -> dict:
    try:
        headers = {"X-HB-Token": _ADMIN_KEY} if _ADMIN_KEY else {}
        resp = httpx.post(
            CHAT_URL,
            json={
                "question": question,
                "company_code": "hanbeom",
                "conversation_history": [],
                "language": "ko",
            },
            headers=headers,
            timeout=30.0,
        )
        if resp.status_code != 200:
            return {
                "question": question, "answer": "",
                "scores": {}, "issues": [f"HTTP_{resp.status_code}"], "ok": False,
            }
        answer = resp.json().get("answer", "")
        result = evaluate(question, answer)
        result["question"] = question
        result["answer"] = answer
        return result
    except Exception as e:
        return {
            "question": question, "answer": "",
            "scores": {}, "issues": [f"ERROR: {e}"], "ok": False,
        }


# ── HTML 리포트 ────────────────────────────────────────────────────────────────

def _score_cell(v) -> str:
    if v is None:
        return '<td style="padding:4px 8px;color:#999;text-align:center">—</td>'
    color = "#2a2" if v == 1 else "#c00"
    label = "✅" if v == 1 else "❌"
    return f'<td style="padding:4px 8px;color:{color};text-align:center;font-weight:bold">{label}</td>'


def make_html_report(results: list[dict], elapsed: float) -> str:
    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    failed = total - passed

    # 이슈 집계
    from collections import Counter
    issue_counts: Counter = Counter()
    for r in results:
        for iss in r.get("issues", []):
            tag = re.sub(r'\(.*\)', '', iss)  # 파라미터 제거
            issue_counts[tag] += 1

    issue_summary = " &nbsp;|&nbsp; ".join(
        f'<b style="color:#c00">{tag}</b>: {cnt}'
        for tag, cnt in issue_counts.most_common()
    )

    rows = ""
    for r in results:
        sc = r.get("scores", {})
        status = "✅" if r["ok"] else "❌"
        issues_str = ", ".join(r.get("issues", [])) or ""
        preview = r["answer"][:100].replace("<", "&lt;").replace(">", "&gt;")
        bg = "#f0fff0" if r["ok"] else "#fff0f0"
        rows += f"""
        <tr style="background:{bg}">
          <td style="padding:4px 8px;text-align:center">{status}</td>
          <td style="padding:4px 8px;white-space:nowrap;max-width:220px;overflow:hidden;text-overflow:ellipsis" title="{r['question'].replace('"','&quot;')}">{r['question'].replace('<','&lt;')[:50]}</td>
          {_score_cell(sc.get('rag'))}
          {_score_cell(sc.get('yaml'))}
          {_score_cell(sc.get('hallucination'))}
          {_score_cell(sc.get('no_result'))}
          <td style="padding:4px 8px;font-size:0.8em;color:#c00">{issues_str}</td>
          <td style="padding:4px 8px;font-size:0.8em;color:#555">{preview}{'…' if len(r['answer']) > 100 else ''}</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<title>한범이 E2E 드로어 테스트</title>
<style>
  body{{font-family:sans-serif;margin:20px;font-size:14px}}
  table{{border-collapse:collapse;width:100%}}
  th{{background:#222;color:#fff;padding:6px 8px;text-align:left;font-size:13px}}
  tr:hover{{opacity:.85}}
</style>
</head><body>
<h2>한범이 드로어 E2E 테스트</h2>
<p>실행: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} | 소요: {elapsed:.1f}s | YAML 기준일: {_LAST_UPDATED}</p>
<p><b style="color:green">PASS {passed}/{total}</b> &nbsp; <b style="color:red">FAIL {failed}/{total}</b></p>
<p>{issue_summary}</p>
<table>
  <tr>
    <th>상태</th><th>질문</th>
    <th title="설명이 포함됐는가">RAG</th>
    <th title="YAML 가격 사용 (가격 질문만)">YAML</th>
    <th title="YAML에 없는 가격 생성 여부">환각</th>
    <th title="불필요한 no_result 없음">정보</th>
    <th>이슈</th><th>답변 미리보기</th>
  </tr>
  {rows}
</table>
</body></html>"""


# ── main ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="scripts/e2e_report.html")
    parser.add_argument("--delay", type=float, default=1.5)
    args = parser.parse_args()

    questions = extract_ko_questions("app/static/index.html")
    print(f"질문 {len(questions)}개 | YAML 기준일: {_LAST_UPDATED} | 유효 가격 범위 {len(_VALID_RANGES)}개")
    print(f"어드민 키: {'있음' if _ADMIN_KEY else '없음 (20건 제한)'}\n")

    results = []
    start = time.time()
    for i, q in enumerate(questions, 1):
        r = run_question(q)
        sc = r.get("scores", {})
        dim = f"RAG={'✅' if sc.get('rag') else '❌'} YAML={'✅' if sc.get('yaml') else ('—' if sc.get('yaml') is None else '❌')} 환각={'✅' if sc.get('hallucination') else '❌'} 정보={'✅' if sc.get('no_result') else '❌'}"
        status = "✅" if r["ok"] else f"❌ {','.join(r.get('issues', []))}"
        print(f"[{i:3}/{len(questions)}] {status}")
        print(f"         {dim} | {q[:40]}")
        results.append(r)
        time.sleep(args.delay)

    elapsed = time.time() - start
    passed = sum(1 for r in results if r["ok"])

    html = make_html_report(results, elapsed)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)

    json_out = args.out.replace(".html", ".json")
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n완료: {passed}/{len(results)} PASS | 리포트: {args.out}")


if __name__ == "__main__":
    main()
