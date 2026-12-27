"""Estimate within-industry orderings on the frozen 5.2 inputs."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "step52"))
from run import interval

from models import BASE, PARAM, LGBMRanker, np, panel, pd


def train():
    p = panel()
    features = p.columns[6:21].tolist()
    d = p[p.eligible].sort_values(["day", "sector", "code"]).copy()
    by = d.groupby(["day", "sector"], sort=False)
    d[features] = d[features] - by[features].transform("mean")
    d["target"] = np.ceil(5 * by.forward.rank(pct=True)) - 1
    result = []
    folds = []
    (ROOT / "models").mkdir(exist_ok=True)
    valid = d[d.day >= "2024-01"]
    for q, v in valid.groupby(pd.to_datetime(valid.day).dt.to_period("Q")):
        cutoff = v.day.min()
        t = d[(d.exit_day < cutoff) & d.target.notna()]
        sizes = t.groupby(["day", "sector"], sort=False).size().to_numpy()
        assert sizes.min() >= 2 and sizes.sum() == len(t) and t.exit_day.max() < cutoff
        model = LGBMRanker(
            **PARAM,
            objective="lambdarank",
            label_gain=list(range(5)),
            lambdarank_truncation_level=13,
        )
        model.fit(t[features], t.target.astype("int32"), group=sizes)
        model.booster_.save_model(str(ROOT / "models" / f"{q}.txt"))
        pred = v[["day", "code", "sector", "forward"]].copy()
        pred["new"] = model.predict(v[features], num_threads=4)
        result.append(pred)
        folds.append(
            {
                "quarter": str(q),
                "train": len(t),
                "groups": len(sizes),
                "last": t.day.max(),
                "exit": t.exit_day.max(),
                "first": cutoff,
                "test": len(v),
            }
        )
    old = pd.read_parquet(
        BASE / "long.parquet", columns=["day", "code", "rank", "forward"]
    ).rename(columns={"rank": "old"})
    new = pd.concat(result).sort_values(["day", "code"])
    joined = new.merge(old, on=["day", "code"], validate="1:1", suffixes=("", "_old"))
    assert len(new) == len(old) == len(joined)
    np.testing.assert_allclose(
        joined.forward, joined.pop("forward_old"), equal_nan=True
    )
    joined.to_parquet(ROOT / "scores.parquet", index=False, compression="zstd")
    pd.DataFrame(folds).to_csv(ROOT / "folds.csv", index=False)
    return joined


def ic(s):
    x = s.dropna(subset=["forward"]).copy()
    keys = [x.day, x.sector]
    values = ["old", "new", "forward"]
    peer = x.groupby(keys)[values].rank()
    pooled = x.groupby("day")[values].rank()

    def centered(rank):
        return rank - rank.groupby(keys).transform("mean")

    def corr(e, g, col):
        def total(y):
            return y.groupby(g).sum()

        return total(e[col] * e.forward) / np.sqrt(
            total(e[col] ** 2) * total(e.forward**2)
        )

    group = pd.DataFrame(
        {k: corr(centered(peer), keys, k) for k in values[:2]}
    ).dropna()
    group.to_csv(ROOT / "industry_ic.csv")
    daily = group.groupby(level="day").mean()
    for k in values[:2]:
        daily["partial_" + k] = corr(centered(pooled), x.day, k)
    daily["delta"] = daily.new - daily.old
    daily["groups"] = group.groupby(level="day").size()
    daily.to_csv(ROOT / "daily_ic.csv")
    metrics = []
    for name, g in [("all", daily), *daily.groupby(daily.index.str[:4])]:
        for k in ["old", "new", "delta", "partial_old", "partial_new"]:
            lo, hi = interval(g[k])
            metrics.append(
                {
                    "period": name,
                    "model": k,
                    "days": len(g),
                    "mean": g[k].mean(),
                    "low": lo,
                    "high": hi,
                    "positive": (g[k] > 0).mean(),
                }
            )
    m = pd.DataFrame(metrics)
    m.to_csv(ROOT / "ic.csv", index=False)
    print(m.to_string(index=False))
    assert np.isclose(
        daily.partial_old.mean(), pd.read_csv(BASE / "sector.csv").ic.iloc[0]
    )
    print(len(x), len(group), len(daily))


if __name__ == "__main__":
    ic(train())
