"""Offline checks on the local frozen panel, and paired date-block uncertainty."""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from fit import partitions, subsets
from panel import OUT, POOL, prices


def block_auc(df, draw=2000, block=5):
    """Circular moving-block bootstrap; reuse same trading dates in each arm."""
    d, idday = np.unique(df.day, return_inverse=True)
    rng = np.random.default_rng(41)
    starts = rng.integers(len(d), size=(draw, (len(d) + block - 1) // block))
    dates = (starts[:, :, None] + np.arange(block)).reshape(draw, -1)[:, : len(d)] % len(d)
    weights = np.array([np.bincount(x, minlength=len(d)) for x in dates])
    y = df.y.to_numpy()

    def ranks(key):
        x = df[key].to_numpy()
        ix = x.argsort()
        splits = np.r_[0, np.flatnonzero(np.diff(x[ix])) + 1]

        def one(w):
            a = w[:, idday[ix]]
            pos = np.add.reduceat(a * y[ix], splits, axis=1)
            neg = np.add.reduceat(a * (1 - y[ix]), splits, axis=1)
            return (pos * (neg.cumsum(1) - 0.5 * neg)).sum(1) / (pos.sum(1) * neg.sum(1))

        assert np.isclose(one(np.ones((1, len(d))))[0], roc_auc_score(y, x))
        return np.concatenate([one(w) for w in np.array_split(weights, 40)])

    base = ranks("price")
    ann = ranks("plus_ann")
    for key in ["plus_news", "plus_ann", "both"]:
        lo, hi = np.quantile(ranks(key) - base, [0.025, 0.975])
        yield dict(
            inputs=key, delta=roc_auc_score(y, df[key]) - roc_auc_score(y, df.price), lo=lo, hi=hi
        )
    lo, hi = np.quantile(ranks("both") - ann, [0.025, 0.975])
    yield dict(
        inputs="both_vs_ann",
        delta=roc_auc_score(y, df.both) - roc_auc_score(y, df.plus_ann),
        lo=lo,
        hi=hi,
    )


def main():
    p = pd.read_parquet(OUT / "panel.parquet")
    o = pd.read_parquet(OUT / "oof.parquet")
    ev = pd.read_parquet(OUT / "screened.parquet")
    ev = ev[ev.eligible].copy()
    idx = prices("000300")[0].index
    assert not p.duplicated(["day", "code"]).any() and p.code.nunique() == len(POOL)
    for h in (1, 3, 5):
        assert (idx.get_indexer(p[f"target{h}"]) - idx.get_indexer(p.day) == h).all()
        assert (p[f"up{h}"] == (p[f"future{h}"] > 0)).all()
    for t, f, dates, groups in subsets(p):
        for fold, train, test in partitions(f, dates):
            parts = o[(o.task == t) & (o.fold == fold)]
            assert parts.groupby(["algo", "target", "inputs"]).size().eq(len(test)).all()
            assert set(parts.day) == set(test.day)
            assert train.target5.max() < test.day.min()
    for code in POOL:
        subset = p[p.code == code]
        prices_day = prices(code)[0].close
        for h in (1, 3, 5):
            assert np.allclose(
                prices_day.loc[subset[f"target{h}"]].to_numpy() / subset.close - 1, subset[f"future{h}"]
            )
        rows = ev[ev.code == code].copy()
        rows["stamp"] = pd.to_datetime(rows.time)
        assert (rows.loc[rows.precision == "date", "stamp"].dt.hour == 23).all()
        for r in subset.sample(6, random_state=15).itertuples():
            end = pd.Timestamp(r.day + " 15:00:00")
            recent = rows[rows.stamp.between(end - pd.Timedelta(days=7), end, inclusive="right")]
            assert r.ann_count == (recent.source == "notice").sum()
            assert r.strict_count == ((recent.source == "notice") & (recent.precision != "date")).sum()
            assert r.media_count == ((recent.source != "notice") & (recent.precision != "date")).sum()
    print("PASS unique keys, 1/3/5-day returns and exchange dates, splits and evidence windows")
    print(
        "recent observations",
        [
            (t, len(f), f.code.nunique(), f.day.nunique(), (f.media_count > 0).sum())
            for t, f, _, _ in subsets(p)
        ],
    )
    results = []
    for m, g in o[(o.task == "recent") & (o.target == "up5")].groupby("algo"):
        wide = g.pivot(index=["day", "code", "y"], columns="inputs", values="score").reset_index()
        for k in [5, 10]:
            results.extend(dict(algo=m, block=k, **r) for r in block_auc(wide, block=k))
    out = pd.DataFrame(results)
    out.to_csv(OUT / "uncertainty.csv", index=False)
    print(out.round(5).to_string(index=False))


if __name__ == "__main__":
    main()
