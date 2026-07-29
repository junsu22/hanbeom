"""
드로어 질문 E2E 테스트
모든 한국어 빠른 질문을 API에 실제 전송하고 결과를 검증한다.

Usage:
    python scripts/e2e_drawer.py
    python scripts/e2e_drawer.py --out report.html
"""
import os
import re
import sys
import time
import json
import argparse
import datetime
import httpx

sys.stdout.reconfigure(encoding='utf-8')

BASE_URL = "https://hanbeom.kr"
CHAT_URL = f"{BASE_URL}/chat"

# Admin API key — bypasses the 20/day rate limit for testing
_ADMIN_KEY = os.getenv("API_KEY", "")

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


def extract_ko_questions(html_path: str) -> list[str]:
    with open(html_path, 'r', encoding='utf-8') as f:
        content = f.read()

    candidates = re.findall(r"'([^'\\\n]{5,80}\?)'", content)

    def is_pure_korean(s: str) -> bool:
        ko = len(re.findall(r'[가-힣]', s))
        thai = len(re.findall(r'[฀-๿]', s))
        chinese = len(re.findall(r'[一-鿿]', s))
        japanese = len(re.findall(r'[぀-ヿ]', s))
        return ko >= 3 and thai == 0 and chinese == 0 and japanese == 0

    return sorted(set(q for q in candidates if is_pure_korean(q)))


def check_answer(answer: str) -> list[str]:
    issues = []
    if any(kw in answer for kw in NO_RESULT_KEYWORDS):
        issues.append("NO_RESULT")
    if len(answer) < 80:
        issues.append("TOO_SHORT")
    if FORMAT_BUG_RE.search(answer):
        issues.append("FORMAT_BUG")
    if SEASON_RE.search(answer):
        issues.append("SEASON_MENTION")
    return issues


def run_question(question: str) -> dict:
    try:
        headers = {"X-HB-Token": _ADMIN_KEY} if _ADMIN_KEY else {}
        resp = httpx.post(
            CHAT_URL,
            json={"question": question, "company_code": "hanbeom", "conversation_history": [], "language": "ko"},
            headers=headers,
            timeout=30.0,
        )
        if resp.status_code != 200:
            return {"question": question, "answer": "", "issues": [f"HTTP_{resp.status_code}"], "ok": False}
        data = resp.json()
        answer = data.get("answer", "")
        issues = check_answer(answer)
        return {"question": question, "answer": answer, "issues": issues, "ok": len(issues) == 0}
    except Exception as e:
        return {"question": question, "answer": "", "issues": [f"ERROR: {e}"], "ok": False}


def make_html_report(results: list[dict], elapsed: float) -> str:
    total = len(results)
    passed = sum(1 for r in results if r["ok"])
    failed = total - passed

    rows = ""
    for r in results:
        status = "✅" if r["ok"] else "❌"
        issues_str = ", ".join(r["issues"]) if r["issues"] else ""
        answer_preview = r["answer"][:120].replace("<", "&lt;").replace(">", "&gt;")
        color = "#f0fff0" if r["ok"] else "#fff0f0"
        rows += f"""
        <tr style="background:{color}">
          <td style="padding:6px 10px">{status}</td>
          <td style="padding:6px 10px;white-space:nowrap">{r['question'].replace('<','&lt;')}</td>
          <td style="padding:6px 10px;color:#c00;font-weight:bold">{issues_str}</td>
          <td style="padding:6px 10px;font-size:0.85em;color:#555">{answer_preview}{'…' if len(r['answer'])>120 else ''}</td>
        </tr>"""

    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8">
<title>한범이 E2E 드로어 테스트</title>
<style>body{{font-family:sans-serif;margin:20px}} table{{border-collapse:collapse;width:100%}} th{{background:#222;color:#fff;padding:8px 10px;text-align:left}} tr:hover{{opacity:.9}}</style>
</head><body>
<h2>한범이 드로어 E2E 테스트</h2>
<p>실행 시각: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')} | 소요: {elapsed:.1f}s</p>
<p><b style="color:green">PASS {passed}/{total}</b> &nbsp; <b style="color:red">FAIL {failed}/{total}</b></p>
<table>
  <tr><th>상태</th><th>질문</th><th>이슈</th><th>답변 미리보기</th></tr>
  {rows}
</table>
</body></html>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="scripts/e2e_report.html")
    parser.add_argument("--delay", type=float, default=0.8, help="초 간격")
    args = parser.parse_args()

    questions = extract_ko_questions("app/static/index.html")
    print(f"질문 {len(questions)}개 추출 완료. 테스트 시작...")

    results = []
    start = time.time()
    for i, q in enumerate(questions, 1):
        r = run_question(q)
        status = "✅" if r["ok"] else f"❌ {','.join(r['issues'])}"
        print(f"[{i:3}/{len(questions)}] {status} | {q[:45]}")
        results.append(r)
        time.sleep(args.delay)

    elapsed = time.time() - start
    html = make_html_report(results, elapsed)
    with open(args.out, 'w', encoding='utf-8') as f:
        f.write(html)

    passed = sum(1 for r in results if r["ok"])
    print(f"\n완료: {passed}/{len(results)} PASS | 리포트: {args.out}")

    # JSON도 저장
    json_out = args.out.replace('.html', '.json')
    with open(json_out, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
