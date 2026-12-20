import csv
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from collect import CODES, ROOT
from corpus import prices, read
from features import events


def audit():
    articles = read(Path("sentiment.json"))
    dates = [r[0] for r in prices("000300")["rows"] if "2026-07-20" <= r[0] <= "2026-12-18"][:-5]
    times = [d + " 15:00:00" for d in dates]
    stats = []
    for code in CODES:
        rows = articles.get(code, [])
        raw = [r[0] for f in (ROOT / code).glob("news-*.json") for r in read(f)["items"] if r[0]]
        fresh = {bisect_left(times, a["time"]) for a in rows if dates[0] <= a["time"] <= times[-1]}
        sources = Counter(a["source"] for a in rows)
        windows = [events(rows, d) for d in dates]
        for d, items in zip(dates, windows):
            end = datetime.fromisoformat(d + " 15:00:00")
            assert all(end - timedelta(days=7) < datetime.fromisoformat(r["time"]) <= end for r in items)
            assert len(items) == len({r["url"] for r in items})
        stats.append(
            dict(
                code=code,
                name=prices(code)["name"],
                first=min(raw)[:10] if raw else "",
                selected=int(code in articles),
                news=sources["news"],
                announcements=sources["notice"],
                fresh=len(fresh),
                active=sum(bool(w) for w in windows),
            )
        )
    with open("coverage.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=stats[0])
        w.writeheader()
        w.writerows(stats)
    print({k: sum(v[k] for v in stats) for k in ("selected", "news", "announcements", "fresh", "active")})
    print([r for r in stats if not r["selected"] or r["code"] == "002594"])
    print("validation dates", dates[54], dates[69], dates[84], dates[-1])
    print("earliest dates", [(c, prices(c)["rows"][0][0]) for c in list(articles)[:2]])


if __name__ == "__main__":
    audit()
