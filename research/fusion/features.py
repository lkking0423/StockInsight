"""Point-in-time feature construction for the frozen Dec 18 experiment."""

import re
import unicodedata
from datetime import datetime
from math import exp, log1p, sqrt
from pathlib import Path

from corpus import prices, read

MARKET = ["r1", "r5", "r20", "ma5gap", "ma20gap", "macd", "rsi", "vol20", "relvol", "excess5"]
TEXT = ["sent", "impact", "conflict", "positive", "negative", "counts", "missing"]
KIT = ["kmean", "kup", "klo", "khi", "kvol"]
CROSS = ["agreement", "shock"]


def events(records, day):
    end = datetime.fromisoformat(day + " 15:00:00")
    out = []
    seen = []
    for r in sorted(records, key=lambda x: x["time"]):
        published = datetime.fromisoformat(r["time"])
        age = (end - published).total_seconds() / 3600
        if not 0 <= age < 168:
            continue
        title = re.sub(r"\W", "", unicodedata.normalize("NFKC", r["title"])).lower()
        tokens = set(zip(title, title[1:]))
        # First publication wins. Detect syndicated titles and identical event suffixes.
        if any(
            age0 - age < 48
            and (
                len(tokens & s) / max(1, min(len(tokens), len(s))) >= 0.72
                or (r["event"] != "其他" and len(title) >= 6 and title[-6:] == t[-6:])
            )
            for age0, s, t in seen
        ):
            continue
        seen.append((age, tokens, title))
        out.append({**r, "weight": r["strength"] * 2 ** (-age / r["half"])})
    assert all(r["time"] <= end.isoformat(" ") for r in out)
    return sorted(out, key=lambda r: -r["weight"])


def text_features(items):
    w = sum(r["weight"] for r in items)
    avg = lambda f: sum(f(r["score"]) * r["weight"] for r in items) / (w or 1)
    polarity = avg(float)
    return dict(
        sent=polarity,
        impact=1 - exp(-w),
        conflict=sqrt(avg(lambda x: (x - polarity) ** 2)),
        positive=avg(lambda x: x > 0.25),
        negative=avg(lambda x: x < -0.25),
        counts=log1p(len(items)),
        missing=int(not items),
    )


def market(bars, bench, i):
    b = bars[i]

    def ret(n):
        return b["close"] / bars[i - n]["close"] - 1

    return dict(
        r1=ret(1),
        r5=ret(5),
        r20=ret(20),
        ma5gap=b["close"] / b["ma5"] - 1,
        ma20gap=b["close"] / b["ma20"] - 1,
        macd=b["macd"] / b["close"],
        rsi=b["rsi14"] / 100,
        vol20=b["volatility20"],
        relvol=b["volume_ratio"],
        excess5=ret(5) - (bench[b["time"]] / bench[bars[i - 5]["time"]] - 1),
    )


def dataset(folder):
    from app.market.features import daily_features

    corpus = read(Path("sentiment.json"))
    index = prices("000300")["rows"]
    bench = {r[0]: float(r[2]) for r in index}
    dates = [d for d in bench if "2026-07-20" <= d <= "2026-12-18"]
    outputs = (
        {(x["code"], x["day"]): x for f in sorted(Path(folder).glob("*.json")) for x in read(f)}
        if folder
        else {}
    )
    train, latest = [], {}
    for code, articles in corpus.items():
        obj = prices(code)
        bars = daily_features(
            [
                dict(time=d, open=float(o), close=float(c), high=float(h), low=float(l), volume=float(v))
                for d, o, c, h, l, v in obj["rows"]
                if d <= dates[-1]
            ]
        )
        byday = {r["time"]: i for i, r in enumerate(bars)}
        for j, day in enumerate(dates):
            if day not in byday or (folder and (code, day) not in outputs):
                continue
            i = byday[day]
            items = events(articles, day)
            x = text_features(items)
            m = market(bars, bench, i)
            k = outputs.get((code, day), {})
            x.update(m, **{f: k[f] for f in KIT if folder})
            x.update(code=code, day=day, agreement=x["sent"] * m["r5"], shock=x["sent"] * m["vol20"])
            if j + 5 < len(dates):
                target = bars[i + 5]
                assert target["time"] == dates[j + 5]
                train.append(
                    dict(
                        x,
                        ret=target["close"] / bars[i]["close"] - 1,
                        label=int(target["close"] > bars[i]["close"]),
                        target=target["time"],
                    )
                )
            elif day == dates[-1]:
                latest[code] = dict(
                    x=x, items=items, bar=bars[i], name=obj["name"], paths=k.get("paths", [])
                )
    return train, latest
