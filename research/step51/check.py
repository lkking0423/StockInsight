"""Check outcome clocks, real fills and the link from model scores to P&L."""

import json, math
import pandas as pd
from experiment import outcome, BASE, snapshot, replay
from sklearn.metrics import roc_auc_score, brier_score_loss
from collections import Counter


def synthetic():
    bars = [dict(day=f"2026-08-{d:02d}", open=10.0, close=10.0) for d in range(1, 10)]
    o = outcome("002594", bars, 0)
    assert o["net"] < 0 and o["exit"] == "term" and o["out"] == bars[6]["day"]
    assert outcome("002594", bars[:6], 0)["status"] == "censored"
    # A gap up from 10 to 10.8 followed by a decline to 10.3.
    gap = [
        bars[0],
        dict(bars[1], open=10.8, close=10.8),
        *[dict(x, open=10.3, close=10.3) for x in bars[2:]],
    ]
    g = outcome("002594", gap, 0)
    assert gap[5]["close"] > gap[0]["close"] and g["net"] < 0 and g["exit"] == "stop"
    assert g["out"] == bars[3]["day"] and g["mature"] == bars[6]["day"]
    bars[1]["open"] = 11
    assert outcome("002594", bars, 0)["status"] == "no_entry"
    bars[1].update(open=10, close=10.9)
    bars[2]["open"] = 9.81
    p = outcome("002594", bars, 0)
    assert p["exit"] == "profit" and p["out"] == bars[3]["day"] and p["net"] < 0


def main():
    synthetic()
    v = pd.read_csv(BASE / "predictions.csv", dtype={"code": str})
    s = json.loads((BASE / "results.json").read_text("utf8"))
    assert all(x["mature"] < x["first"] for x in s["splits"])
    stock = snapshot()["stocks"]
    test = v[v.code.isin(stock) & (v.day >= "2026-07-20")].copy()
    audit = []
    ends = Counter()
    for c, x in stock.items():
        labels = test[test.code == c].set_index("day").to_dict("index")
        path, orders = replay(c, labels, "new", True, True)
        anchor = None
        for o in orders:
            if o.get("blocked"):
                continue
            if o["side"] == "BUY":
                assert anchor is None
                anchor = o["signal"]
            else:
                lab = labels[anchor]
                assert lab["out"] == o["day"] and (lab["net"] > 0) == (o["pnl"] > 0)
                ends[o["reason"]] += 1
                audit.append(
                    dict(
                        code=c,
                        signal=anchor,
                        out=o["day"],
                        pnl=o["pnl"],
                        label=lab["paid"],
                    )
                )
                anchor = None
        altered = {k: dict(z) for k, z in labels.items()}
        cutoff = path[63]["day"]
        for day, lab in altered.items():
            if day > cutoff:
                lab["new"] = 1 - lab["new"]
            if lab["status"] == "ok" and lab["mature"] > cutoff:
                lab["net"] = -lab["net"]
        p2, _ = replay(c, altered, "new", True, True)
        assert path[:64] == p2[:64]
    assert len(audit) == s["portfolios"]["aligned"]["closed"]
    old = pd.DataFrame(
        [
            dict(code=c, day=b["day"], online=b["score"])
            for c, val in stock.items()
            for b in val["rows"]
        ]
    )
    test = test.merge(old, on=["day", "code"], validate="1:1")
    assert len(test) == 2673
    z = test[test.status == "ok"]
    result = dict(
        online_auc=roc_auc_score(z.paid, z.online),
        online_brier=brier_score_loss(z.paid, z.online),
        online_accuracy=float((z.paid == (z.online >= 0.5)).mean()),
        flips=int((z.paid != z.up5).sum()),
        failed_rises=int(((z.paid == 0) & (z.up5 == 1)).sum()),
        profitable_despite_nonrise=int(((z.paid == 1) & (z.up5 == 0)).sum()),
        verified_closed=len(audit),
        reasons=dict(ends),
    )
    a, b = s["portfolios"]["online"], s["portfolios"]["aligned"]
    result["cash_scaled_old"] = a["ret"] * b["exposure"] / a["exposure"]
    result["saved_cost"] = a["cost"] - b["cost"]
    result["after_cost_gap_per_million"] = (b["ret"] - a["ret"]) * 1e6
    result["gross_gap_per_million"] = (
        result["after_cost_gap_per_million"] - result["saved_cost"]
    )
    (BASE / "checks.json").write_text(json.dumps(result, indent=2) + "\n", "utf8")
    print(result)


if __name__ == "__main__":
    main()
