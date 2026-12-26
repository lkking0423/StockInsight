"""Run from the repository root using the backend Python environment."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

base = Path(__file__).resolve().parent
sys.path.insert(0, str(base.parents[1] / "backend"))
from app.backtest import DEFAULT, drawdown, simulate
from app.strategy import DATA, snapshot


def evaluate():
    records, results, curve = [], {}, []
    for mode in ("kit", "swarm", "review", "full", "free"):
        runs = [
            simulate(
                c, "full" if mode == "free" else mode, free=mode == "free", detail=False
            )
            for c in snapshot()["stocks"]
        ]
        days = [p["day"] for p in runs[0]["path"]]
        assert all([p["day"] for p in s["path"]] == days for s in runs)
        m = [s["metrics"] for s in runs]
        portfolio = {}
        for k in ["nav", "hold", "index"]:
            xs = [mean(p[k] for p in col) for col in zip(*(s["path"] for s in runs))]
            dd, i, j = drawdown(xs)
            portfolio[k] = dict(ret=xs[-1] - 1, dd=dd, peak=days[i], bottom=days[j])
            if mode == "full":
                if not curve:
                    curve = [{"day": d} for d in days]
                for row, val in zip(curve, xs):
                    row[k] = val
        for k in ["closed", "wins", "blocked", "veto"]:
            portfolio[k] = sum(v[k] for v in m)
        for k in ["fees", "impact", "turnover", "exposure"]:
            portfolio[k] = mean(v[k] for v in m)
        portfolio["positive"] = sum(v["nav"]["ret"] > 0 for v in m)
        portfolio["beat"] = sum(v["nav"]["ret"] > v["hold"]["ret"] for v in m)
        portfolio["actions"] = dict(
            Counter(p["order"]["action"] for s in runs for p in s["path"])
        )
        portfolio["exits"] = dict(
            Counter(
                p["order"]["key"]
                for s in runs
                for p in s["path"]
                if p["order"]["action"] == "SELL"
            )
        )
        if mode == "full":
            j0 = days.index(portfolio["nav"]["peak"])
            j1 = days.index(portfolio["nav"]["bottom"])
            changes = {
                s["code"]: (s["path"][j1]["nav"] - s["path"][j0]["nav"]) / len(runs)
                for s in runs
            }
            portfolio["dd_contributions"] = dict(
                sorted(changes.items(), key=lambda x: x[1])
            )
            portfolio["exposure_matched_hold"] = (
                portfolio["hold"]["ret"] * portfolio["exposure"]
            )
            portfolio["drawdown_closed"] = dict(
                Counter(
                    p["order"]["key"]
                    for s in runs
                    for p in s["path"][j0:j1]
                    if p["order"]["action"] == "SELL"
                )
            )
            portfolio["open_count"] = sum(s["path"][-1]["qty"] > 0 for s in runs)
        results[mode] = portfolio
        for s in runs:
            v = s["metrics"]
            records.append(
                dict(
                    mode=mode,
                    code=s["code"],
                    ret=v["nav"]["ret"],
                    dd=v["nav"]["dd"],
                    hold=v["hold"]["ret"],
                    index=v["index"]["ret"],
                    **{k: x for k, x in v.items() if not isinstance(x, dict)},
                )
            )
    for name, rows in [("comparison", records), ("curve", curve)]:
        with open(base / (name + ".csv"), "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    results["config"] = DEFAULT
    results["sha256"] = hashlib.sha256(DATA.read_bytes()).hexdigest()
    (base / "summary.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf8"
    )
    web = base.parents[1] / "frontend/src/lib/study.json"
    web.write_text(
        json.dumps(dict(results=results, curve=curve), separators=(",", ":")) + "\n",
        encoding="utf8",
    )
    return results


if __name__ == "__main__":
    for k, v in list(evaluate().items())[:5]:
        print(k, v)
