"""Join frozen, past-only inputs. Run with the 4.1 cpu41 directory as argument."""

import csv
import gzip
import json
import os
import sys
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]
os.chdir(sys.argv[1])
sys.path.insert(0, os.getcwd())
from panel import prices

x = pd.read_csv(root / "research/fusion/snapshot/panel.csv.gz", dtype={"code": str})
# Explicit whitelist: no future returns, targets or evaluation labels.
x = x[
    [
        "code",
        "day",
        "sent",
        "missing",
        "r5",
        "r20",
        "vol20",
        "relvol",
        "rsi",
        "excess5",
        "kmean",
        "kup",
        "klo",
        "khi",
    ]
]
scores = pd.read_parquet(
    "data/oof.parquet",
    filters=[
        ("task", "=", "timed"),
        ("target", "=", "up5"),
        ("algo", "=", "LGB"),
        ("inputs", "=", "plus_ann"),
    ],
)
x = x.merge(
    scores[["code", "day", "score", "fold"]], on=["code", "day"], validate="1:1"
)
assert len(x) == 2673 and x.code.nunique() == 27
names = pd.read_csv("data/by_stock.csv", dtype={"code": str}).set_index("code").name
ev = pd.read_parquet("data/screened.parquet")
ev = ev[ev.eligible & (ev.precision != "date") & (ev.time >= "2026-07-13")]
days = sorted(x.day.unique())
bench = prices("000300")[0].loc[days[0] : days[-1]]
assert days == list(bench.index)
splits = {
    r["fold"]: r["label_end"]
    for r in csv.DictReader(open("data/splits.csv"))
    if r["task"] == "timed"
}
stocks = {}
for code, sub in x.groupby("code"):
    df = prices(code)[0].loc[days]
    assert df.volume.min() > 0 and not df.isna().any().any()
    # Publication is a historical proxy. Keep acquisition time separate for audit.
    retrieved = {}
    for source in ("notice", "news", "sina"):
        for path in sorted((Path("raw") / code).glob(source + "-*.json")):
            page = json.loads(path.read_text("utf8"))
            for stamp, _, _, url, _ in page["items"]:
                if url:
                    k = (source, stamp, url)
                    retrieved[k] = min(
                        retrieved.get(k, page["retrieved"]), page["retrieved"]
                    )
    docs = [
        dict(
            id=t.key,
            time=t.time,
            precision=t.precision,
            collectedUtc=retrieved[(t.source, t.time, t.url)],
            title=t.title[:72],
            url=t.url,
            event=t.event,
            dir=int(t.direction),
            source=t.source,
        )
        for t in ev[ev.code == code].sort_values("time").itertuples()
        if t.url.startswith("https://")
    ]
    rows = []
    for r in sub.sort_values("day").to_dict("records"):
        date = r.pop("day")
        assert splits[r["fold"]] < date
        r.pop("code")
        row = {k: round(v, 7) if isinstance(v, float) else v for k, v in r.items()}
        rows.append(
            dict(
                **row,
                day=date,
                open=df.at[date, "open"],
                close=df.at[date, "close"],
                index=bench.at[date, "close"],
            )
        )
    assert [r["day"] for r in rows] == days
    stocks[code] = dict(
        name=names[code],
        rows=rows,
        docs=[d for d in docs if d["time"] <= days[-1] + " 15:00:00"],
    )
out = root / "backend/data/step5.json.gz"
out.write_bytes(
    gzip.compress(
        json.dumps(
            dict(splits=splits, stocks=stocks),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode(),
        mtime=0,
    )
)
print(out, out.stat().st_size, sum(len(s["docs"]) for s in stocks.values()))
