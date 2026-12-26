"""Paired sensitivity checks on frozen returns. No tuning or live data calls."""

import csv
import json
from math import prod
from pathlib import Path
from random import Random
from statistics import mean
import sys

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parents[1] / "backend"))
from app.backtest import DEFAULT, simulate, drawdown
from app.strategy import snapshot


def compute(mode, slip=10):
    ledgers = [
        simulate(c, mode, dict(DEFAULT, slip=slip), detail=False)
        for c in snapshot()["stocks"]
    ]
    return [mean(p["nav"] for p in col) for col in zip(*(l["path"] for l in ledgers))]


def changes(nav):
    return [y / x for x, y in zip(nav, nav[1:])]


def interval(a, b, block, reps=5000):
    # Jointly sample whole trading days; never split the 27 names.
    rng = Random(500)
    delta = []
    n = len(a)
    for _ in range(reps):
        ids = []
        while len(ids) < n:
            start = rng.randrange(n)
            ids.extend((start + j) % n for j in range(block))
        ids = ids[:n]
        delta.append(prod(a[i] for i in ids) - prod(b[i] for i in ids))
    delta.sort()
    return dict(low=delta[int(0.025 * reps)], high=delta[int(0.975 * reps) - 1])


def audit():
    with (base / "curve.csv").open() as f:
        rows = list(csv.DictReader(f))
    dates = [s["day"] for s in rows]
    nav = [float(s["nav"]) for s in rows]
    assert nav == compute("full")
    review = compute("review")
    out = dict(
        feedback_delta=nav[-1] - review[-1],
        bootstrap={k: interval(changes(nav), changes(review), k) for k in (5, 10)},
        months={},
        slippage={},
    )
    for month in sorted(set(d[:7] for d in dates)):
        inds = [i for i, d in enumerate(dates) if d[:7] == month]
        i = max(0, min(inds) - 1)
        j = max(inds)
        out["months"][month] = {
            k: v[j] / v[i] - 1 for k, v in [("full", nav), ("review", review)]
        }
    for cost in (0, 10, 20):
        path = compute("full", cost)
        out["slippage"][cost] = dict(ret=path[-1] - 1, dd=drawdown(path)[0])
    # Ledger includes blocked attempts, excludes unexecuted last-close instructions.
    with (base / "trades.csv").open("w", encoding="utf8", newline="") as f:
        keys = (
            "code signal day side open price qty fee impact pnl blocked reason".split()
        )
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        for code in snapshot()["stocks"]:
            for p in simulate(code, detail=False)["path"]:
                if p["tx"]:
                    writer.writerow(dict(code=code, **p["tx"]))
    (base / "audit.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf8")
    return out


if __name__ == "__main__":
    print(audit())
