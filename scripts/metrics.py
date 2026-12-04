"""매일 사용 지표를 모아 metrics/daily.csv에 쌓고 README의 지표 표를 갱신합니다.

💡 쉽게 말해: Supabase에 쌓인 후기·피드백을 하루 한 번 세어서 기록장(CSV)에 적고,
README 맨 위 숫자를 최신으로 바꿔 주는 스크립트예요. (GitHub Actions가 매일 자정에 실행)
"""
import csv
import json
import os
import re
import urllib.request
from datetime import datetime, timedelta, timezone

URL = os.environ["SUPABASE_URL"].rstrip("/") + "/rest/v1/"
KEY = os.environ["SUPABASE_KEY"]
BOARD_TOTAL = 45  # 화이트보드 가게 수
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "metrics", "daily.csv")
README = os.path.join(ROOT, "README.md")
FIELDS = ["date", "reviews", "reviewers", "avg_rating", "places_reviewed", "board_coverage_pct",
          "g1", "g2", "g3", "g4", "no_group", "feedback_total", "feedback_open", "feedback_done"]


def get(path):
    req = urllib.request.Request(URL + path, headers={"apikey": KEY})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def collect():
    rows = get("reviews?select=uid,body")
    fb = get("feedback?select=status")
    items, reviewers = [], 0
    for d in rows:
        its = (d.get("body") or {}).get("items") or {}
        valid = [(k, v) for k, v in its.items() if isinstance(v, dict) and 0.5 <= float(v.get("r") or 0) <= 5]
        if valid:
            reviewers += 1
        items += valid
    pids = {k.split("~")[0] for k, _ in items}
    board = {p for p in pids if p.startswith("b")}
    g = {n: sum(1 for _, v in items if int(v.get("g") or 0) == n) for n in range(5)}
    n = len(items)
    return {
        "date": datetime.now(timezone(timedelta(hours=9))).strftime("%Y-%m-%d"),
        "reviews": n,
        "reviewers": reviewers,
        "avg_rating": round(sum(float(v["r"]) for _, v in items) / n, 2) if n else "",
        "places_reviewed": len(pids),
        "board_coverage_pct": round(len(board) / BOARD_TOTAL * 100, 1),
        "g1": g[1], "g2": g[2], "g3": g[3], "g4": g[4], "no_group": g[0],
        "feedback_total": len(fb),
        "feedback_open": sum(1 for f in fb if f.get("status") in ("접수", "진행 중")),
        "feedback_done": sum(1 for f in fb if f.get("status") == "완료"),
    }


def save_csv(today):
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    data = []
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, encoding="utf-8") as f:
            data = [r for r in csv.DictReader(f) if r["date"] != today["date"]]
    data.append({k: today[k] for k in FIELDS})
    data.sort(key=lambda r: r["date"])
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(data)
    return data


def update_readme(data):
    t = data[-1]
    prev = data[-8] if len(data) >= 8 else data[0]
    delta = int(t["reviews"]) - int(prev["reviews"])
    done_rate = f"{int(t['feedback_done']) / int(t['feedback_total']) * 100:.0f}%" if int(t["feedback_total"]) else "–"
    block = "\n".join([
        f"_매일 자정(KST) GitHub Actions가 자동 갱신 · 기준일 {t['date']}_",
        "",
        "| 지표 | 값 |",
        "|---|---|",
        f"| 누적 후기 | **{t['reviews']}개** (최근 7일 {delta:+d}) |",
        f"| 후기 남긴 기기 수 | {t['reviewers']}대 |",
        f"| 평균 별점 | {t['avg_rating'] or '–'} |",
        f"| 보드 후기 커버리지 | {t['board_coverage_pct']}% (보드 45곳 중 후기 1개 이상) |",
        f"| 조별 후기 (1·2·3·4조 / 조 없음) | {t['g1']} · {t['g2']} · {t['g3']} · {t['g4']} / {t['no_group']} |",
        f"| 피드백 (전체 / 처리 대기 / 완료율) | {t['feedback_total']} / {t['feedback_open']} / {done_rate} |",
        "",
        "전체 기록: [`metrics/daily.csv`](metrics/daily.csv)",
    ])
    with open(README, encoding="utf-8") as f:
        text = f.read()
    new = re.sub(r"(<!--METRICS:START-->\n).*?(\n<!--METRICS:END-->)", lambda m: m.group(1) + block + m.group(2), text, flags=re.S)
    with open(README, "w", encoding="utf-8", newline="\n") as f:
        f.write(new)


if __name__ == "__main__":
    today = collect()
    update_readme(save_csv(today))
    print(json.dumps(today, ensure_ascii=False))
