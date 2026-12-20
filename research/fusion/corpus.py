"""Local Eastmoney snapshot -> deduplicated, timestamped text evidence."""

import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

from collect import CODES, ROOT, save


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def prices(code):
    return read(ROOT / code / "prices.json")


def titles(code):
    name = prices(code)["name"]
    rows = []
    for f in sorted((ROOT / code).glob("*-*.json")):
        src = f.stem.split("-")[0]
        for stamp, title, body, url in read(f)["items"]:
            if not stamp or not url.startswith(("https://", "http://")):
                continue
            if not "2026-07-11" <= stamp <= "2026-12-18 15:00:00":
                continue
            if len(stamp) != 19:
                continue
            dt.datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S")
            t = unicodedata.normalize("NFKC", title)
            if src == "news" and (
                re.search(
                    "港股|沪股通|深股通|融资买入|融券卖出|资金流向|龙虎榜|大宗交易|融资余额|早盘涨|早盘跌|净流入|涨停板|净流出|收评|北向资金|今日涨|今日跌|马斯克忆|芒格|恒大汽车|数读IPO",
                    t,
                )
                or (t.find(unicodedata.normalize("NFKC", name)) > 14 and not t.startswith(("【", "公告")))
            ):
                continue
            if src == "notice" and re.search(
                "法律意见|议事规则|会议决议|董事会决议|制度|章程|核查意见|议案|工作报告|活动记录表|投资者关系管理|提示性公告|股东会通知",
                t,
            ):
                continue
            rows.append(dict(time=stamp, title=title, source=src, url=url))
    return dedup(rows)


def dedup(rows):
    seen = set()
    for r in sorted(rows, key=lambda x: x["time"]):
        key = re.sub(r"\W", "", unicodedata.normalize("NFKC", r["title"]))
        if key in seen or r["url"] in seen:
            continue
        seen.update([key, r["url"]])
        yield r


def sample():
    dates = [r[0] for r in prices("000300")["rows"] if "2026-07-20" <= r[0] <= "2026-12-18"]
    corpus = {}
    for code in CODES:
        obj = prices(code)
        news = [r[0] for f in (ROOT / code).glob("news-*.json") for r in read(f)["items"] if r[0]]
        # Avoid treating truncated media histories as days with no news.
        if not news or min(news)[:10] > "2026-07-10" or len(news) < 40:
            print("short search history", code)
            continue
        bars = obj["rows"]
        if not all(d in [r[0] for r in bars] for d in dates) or obj["adjustment"] != "qfq":
            print("incomplete bars or no qfq", code)
            continue
        corpus[code] = list(titles(code))
    return dates, corpus


if __name__ == "__main__":
    dates, corpus = sample()
    save(Path("evidence.json"), corpus)
    rows = sum(corpus.values(), [])
    print(
        len(corpus),
        "stocks",
        len(dates),
        "sessions",
        dates[0],
        dates[-1],
        (len(dates) - 5) * len(corpus),
        "labelled stock days",
    )
    print(
        len(rows),
        "records",
        sum(r["source"] == "news" for r in rows),
        "news",
        len({r["url"] for r in rows}),
        "distinct links",
    )
    import bisect

    close = [d + " 15:00:00" for d in dates]
    n = sum(
        len(
            {
                i
                for a in arts
                if (i := bisect.bisect_left(close, a["time"])) < len(close) - 5 and a["time"] >= dates[0]
            }
        )
        for arts in corpus.values()
    )
    print("labelled days with fresh text", n)
    print("BYD", len(corpus["002594"]), [r["title"] for r in corpus["002594"][-13:]])
