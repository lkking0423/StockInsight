"""Matched LightGBM targets and a factorial, long-only execution study."""

import os

for key in (
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
):
    os.environ[key] = "4"
os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
import sys, json, math
from pathlib import Path
from statistics import mean
import pandas as pd

from sklearn.metrics import roc_auc_score, brier_score_loss
from lightgbm import LGBMClassifier

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parents[1] / "backend"))
sys.path.insert(0, str(BASE.parent / "step5"))
from app.strategy import snapshot, ballots, aggregate, feedback, retrieve, decide, clip
from app.backtest import Account, DEFAULT, INITIAL, drawdown, simulate
from audit import changes, interval

BUY = dict(action="BUY", target=DEFAULT["cap"], reason="reference")
SELL = dict(action="SELL", target=0.0, reason="exit")


def trigger(account, close, age):
    gain = account.change(close)
    if gain <= -DEFAULT["loss"]:
        return "stop"
    if gain >= DEFAULT["profit"]:
        return "profit"
    if age >= 5:
        return "term"
    return None


def outcome(code, bars, i):
    if i + 6 >= len(bars):
        return dict(status="censored")
    if any(
        not math.isfinite(b["open"]) or not math.isfinite(b["close"])
        for b in bars[i : i + 7]
    ):
        return dict(status="gap")
    a = Account()
    tx = a.fill(code, bars[i], bars[i + 1], BUY, DEFAULT["slip"])
    if tx["blocked"]:
        return dict(status="no_entry")
    reason = None
    for j in range(i + 1, len(bars) - 1):
        reason = reason or trigger(a, bars[j]["close"], j - i)
        if not reason:
            continue
        if not math.isfinite(bars[j + 1]["open"]):
            return dict(status="gap")
        sale = a.fill(code, bars[j], bars[j + 1], SELL, DEFAULT["slip"])
        if sale["blocked"]:
            continue
        return dict(
            status="ok",
            out=bars[j + 1]["day"],
            mature=bars[max(i + 6, j + 1)]["day"],
            net=sale["pnl"] / (tx["qty"] * tx["price"] + tx["fee"]),
            exit=reason,
        )
    return dict(status="censored")


def dataset():
    f = pd.read_parquet(BASE / "inputs.parquet")
    columns = list(f.columns[4:])
    assert (
        list(f.columns[:4]) == ["code", "day", "up5", "target5"] and len(columns) == 35
    )
    b = pd.read_parquet(BASE / "bars.parquet")
    tags = []
    for c, block in b.groupby("code"):
        bars = block.to_dict("records")
        for i, row in enumerate(bars):
            tags.append(dict(code=c, day=row["day"], **outcome(c, bars, i)))
    d = f.merge(pd.DataFrame(tags), on=["code", "day"], validate="1:1")
    d["paid"] = (d.net > 0).astype(int).where(d.status == "ok")
    assert len(d) == len(f) and d[columns].notna().all().all()
    return d, columns


def train(d, columns):
    path = BASE / "models"
    path.mkdir(exist_ok=True)
    splits = []
    valid = []
    for start, end in [
        ("2026-04", "2026-07"),
        ("2026-07", "2026-10"),
        ("2026-10", "2027-01"),
    ]:
        v = d[(d.day >= start) & (d.day < end)].copy()
        cutoff = v.day.min()
        t = d[(d.status == "ok") & (d.mature < cutoff) & (d.target5 < cutoff)]
        assert t.day.max() < t.mature.max() < cutoff
        splits.append(
            dict(
                fold=start,
                n=len(t),
                end=t.day.max(),
                mature=t.mature.max(),
                first=cutoff,
                valid=len(v),
            )
        )
        for col, name in [("up5", "old"), ("paid", "new")]:
            tree = LGBMClassifier(
                device_type="cpu",
                n_jobs=4,
                n_estimators=70,
                num_leaves=9,
                min_child_samples=100,
                learning_rate=0.04,
                reg_lambda=8,
                random_state=41,
                deterministic=True,
                force_col_wise=True,
                verbosity=-1,
            )
            tree.fit(t[columns], t[col].astype(int))
            v[name] = tree.predict_proba(v[columns])[:, 1]
            tree.booster_.save_model(str(path / (start + "-" + name + ".txt")))
        v["fold"] = start
        valid.append(v)
    return pd.concat(valid), splits


def evaluate(v):
    rows = []
    for key, x in [
        ("all", v),
        ("trade", v[v.code.isin(snapshot()["stocks"]) & (v.day >= "2026-07-20")]),
    ]:
        for fold, g in [("total", x), *x.groupby("fold")]:
            z = g[g.status == "ok"]
            for mdl in ("old", "new"):
                p = z[mdl]
                y = z.paid
                aucs = [
                    roc_auc_score(by.paid, by[mdl])
                    for _, by in z.groupby("day")
                    if by.paid.nunique() == 2
                ]
                rows.append(
                    dict(
                        scope=key,
                        fold=fold,
                        model=mdl,
                        n=len(y),
                        trading_days=len(aucs),
                        auc=roc_auc_score(y, p),
                        day_auc=mean(aucs),
                        brier=brier_score_loss(y, p),
                        acc=float(((p >= 0.5) == y).mean()),
                        no_profit=float(1 - y.mean()),
                        changed=float((z.up5 != y).mean()),
                        positive_share=float((p >= 0.5).mean()),
                    )
                )
    return rows


def prior(rows, votes, i, labels):
    """Only settled, fully observable contracts from before this month."""
    past = []
    weights = []
    for j in range(i):
        s = labels[rows[j]["day"]]
        if s["status"] == "ok" and s["mature"] < rows[i]["day"]:
            past.append((j, s["net"]))
    for k in range(24):
        hits = [
            1 if votes[j][k]["action"] * ret > 0 else -1
            for j, ret in past
            if votes[j][k]["action"]
        ]
        weights.append(clip(1 + sum(hits) / (20 + len(hits)), 0.6, 1.4))
    return weights, past


def replay(code, labels, score, contract, aligned):
    stock = snapshot()["stocks"][code]
    rows = [
        dict(r, score=round(labels[r["day"]][score], 7)) if score else r
        for r in stock["rows"]
    ]
    votes = [list(ballots(r)) for r in rows]
    a = Account()
    pending = None
    orders = []
    values = []
    entered = None
    blocked_exit = False
    for i, r in enumerate(rows):
        if i and pending["action"] != "HOLD":
            tx = a.fill(code, rows[i - 1], r, pending, DEFAULT["slip"])
            orders.append(dict(code=code, **tx))
            blocked_exit = bool(tx["blocked"] and tx["side"] == "SELL")
            if not tx["blocked"] and tx["side"] == "BUY":
                entered = i
        if not i or rows[i - 1]["day"][:7] != r["day"][:7]:
            w, past = (
                prior(rows, votes, i, labels) if aligned else feedback(rows, votes, i)
            )
        news, memory = retrieve(r, stock["docs"], rows, past)
        if aligned:
            for m in memory:
                m["mature"] = labels[m["day"]]["mature"]
                assert m["mature"] < r["day"]
        evidence = dict(row=r, stats=aggregate(votes[i], w), news=news, memory=memory)
        if a.qty and contract:
            reason = (
                "retry" if blocked_exit else trigger(a, r["close"], i - entered + 1)
            )
            pending = dict(
                action="SELL" if reason else "HOLD",
                target=0.0 if reason else a.weight(r["close"]),
                reason=reason or "hold",
            )
        else:
            pending = decide(evidence, "full", DEFAULT, a)
        values.append(
            dict(
                day=r["day"],
                nav=a.value(r["close"]) / INITIAL,
                weight=a.weight(r["close"]),
                action=pending["action"],
            )
        )
    return values, orders


def portfolios(panel):
    pool = snapshot()["stocks"]
    labels = {
        c: g.set_index("day").to_dict("index")
        for c, g in panel[panel.code.isin(pool)].groupby("code")
    }
    variants = [
        ("online", None, False, False),
        ("matched", "old", False, False),
        ("label", "new", False, False),
        ("exit", "old", True, False),
        ("joint", "new", True, False),
        ("aligned", "new", True, True),
    ]
    output = {}
    curves = {}
    ledger = []
    stock_scores = []
    for name, key, contract, aligned in variants:
        values = []
        orders = []
        for c in pool:
            path, tx = replay(c, labels[c], key, contract, aligned)
            if name == "online":
                ref = simulate(c, detail=False)["path"]
                assert [r["nav"] for r in ref] == [r["nav"] for r in path]
            values.append(path)
            orders.extend(tx)
            if name == "aligned":
                stock_scores.append(
                    dict(
                        code=c,
                        ret=path[-1]["nav"] - 1,
                        dd=drawdown([x["nav"] for x in path])[0],
                    )
                )
        curve = [mean(y["nav"] for y in col) for col in zip(*values)]
        curves[name] = curve
        closed = [t for t in orders if t.get("pnl") is not None]
        trades = [t for t in orders if not t.get("blocked")]
        ledger.extend(dict(arm=name, **t) for t in orders)
        output[name] = dict(
            ret=curve[-1] - 1,
            dd=drawdown(curve)[0],
            closed=len(closed),
            wins=sum(s["pnl"] > 0 for s in closed),
            exposure=mean(x["weight"] for p in values for x in p),
            cost=sum(t["impact"] + t["fee"] for t in trades) / len(pool),
            profitable=sum(p[-1]["nav"] > 1 for p in values),
        )
    pd.DataFrame(dict(day=[x["day"] for x in values[0]], **curves)).to_csv(
        BASE / "curves.csv", index=False
    )
    pd.DataFrame(ledger).to_csv(BASE / "orders.csv", index=False)
    pd.DataFrame(stock_scores).to_csv(BASE / "per_stock.csv", index=False)
    for left, right in [("aligned", "online"), ("joint", "exit"), ("label", "matched")]:
        output[left]["delta_vs_" + right] = dict(
            delta=curves[left][-1] - curves[right][-1],
            **interval(changes(curves[left]), changes(curves[right]), 10),
        )
    return output


def main():
    d, features = dataset()
    v, splits = train(d, features)
    result = dict(
        splits=splits,
        labels=v.status.value_counts().to_dict(),
        metrics=evaluate(v),
        portfolios=portfolios(v),
    )
    v[
        [
            "day",
            "code",
            "fold",
            "up5",
            "old",
            "new",
            "status",
            "out",
            "mature",
            "exit",
            "net",
            "paid",
        ]
    ].to_csv(BASE / "predictions.csv", index=False)
    (BASE / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", "utf8"
    )
    print("Predictions", result["labels"], splits)
    print(pd.DataFrame(result["metrics"]).round(5).to_string(index=False))
    for k, v in result["portfolios"].items():
        print(k, v)


if __name__ == "__main__":
    main()
