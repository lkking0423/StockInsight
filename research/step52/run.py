"""Rerun all tests using frozen daily inputs."""

import sys

from ledger import K, replay
from models import BASE, SEED, np, pd
from models import main as train


def interval(x, window=10, compound=False):
    x = np.asarray(x)
    assert np.isfinite(x).all()
    rng = np.random.default_rng(SEED + window)
    means = []
    for _ in range(20):
        idx = (
            rng.integers(len(x), size=(250, (len(x) + window - 1) // window, 1))
            + np.arange(window)
        ) % len(x)
        sample = x[idx.reshape(250, -1)[:, : len(x)]]
        if compound:
            v = np.prod(1 + sample, axis=1)
            means.extend(v[:, 0] - v[:, 1])
        else:
            means.extend(np.mean(sample, axis=1))
    return np.quantile(means, [0.025, 0.975])


def rank_metrics(s, arm):
    # Membership and predicted top ten before removing unavailable outcomes.
    pred = s.groupby("day")[arm].rank(ascending=False, method="first")
    top = pred <= K
    bottom = pred > s.groupby("day").code.transform("size") - K
    group = np.ceil(pred * 5 / s.groupby("day").code.transform("size")).astype(int)
    r = s[s.forward.notna()].copy()
    g = r.groupby("day")
    x = g[arm].rank()
    y = g.forward.rank()
    u = x - x.groupby(r.day).transform("mean")
    v = y - y.groupby(r.day).transform("mean")

    def by_day(q):
        return q.groupby(r.day).sum()

    ic = by_day(u * v) / np.sqrt(by_day(u**2) * by_day(v**2))
    daily = g.forward.agg(n="count", pool="mean")
    daily["ic"] = ic
    daily["top"] = r.excess.where(top).groupby(r.day).mean()
    daily["bottom"] = r.excess.where(bottom).groupby(r.day).mean()
    for j in range(1, 6):
        daily["q" + str(j)] = r.excess.where(group == j).groupby(r.day).mean()
    daily["spread"] = daily.top - daily.bottom
    daily["arm"] = arm
    daily["quarter"] = g.quarter.first()
    assert np.isfinite(daily.ic).all()
    return daily.reset_index()


def summarize(d, period):
    z = d.ic
    row = {
        "period": period,
        "arm": d.arm.iloc[0],
        "days": len(z),
        "pairs": d.n.sum(),
        "ic": z.mean(),
        "icir": z.mean() / z.std(),
        "positive": (z > 0).mean(),
    }
    for k in [5, 10, 20] if period == "all" else [10]:
        row["lower" + str(k)], row["upper" + str(k)] = interval(z, k)
    for key in ["top", "bottom", "spread", "q1", "q2", "q3", "q4", "q5"]:
        row[key] = d[key].mean()
    row["top_lo"], row["top_hi"] = interval(d.top)
    return row


def sector_test(s, panel):
    # Exploratory, added after observing the primary sample.
    x = s.merge(panel[["day", "code", "sector"]], on=["day", "code"], validate="1:1")
    x = x[x.forward.notna()].copy()
    # Partial correlation of pooled ranks, removing same-day sector means.
    cols = ["rank", "forward"]
    ranks = x.groupby("day")[cols].rank()
    e = ranks - ranks.groupby([x.day, x.sector]).transform("mean")
    sums = lambda z: z.groupby(x.day).sum()
    ic = sums(e["rank"] * e.forward) / np.sqrt(
        sums(e["rank"] ** 2) * sums(e.forward**2)
    )
    t, r, c, l = replay(panel, s, ["rank"], sector_control=True)
    lo, hi = interval(ic)
    ret = c[["rank", "random"]].pct_change()
    ret.iloc[0] = c[["rank", "random"]].iloc[0] - 1
    a, b = interval(ret, 10, True)
    assert l[(l.arm == "rank") & (l.side == "BUY")].shape[0] == 1430
    pd.DataFrame(
        [
            {
                "ic": ic.mean(),
                "low": lo,
                "high": hi,
                "random": r.ret.mean(),
                "pct": t.loc["rank", "percentile"],
                "net_delta": t.loc["rank", "ret"] - r.ret.mean(),
                "delta_low": a,
                "delta_high": b,
                "exposure": r.exposure.mean(),
            }
        ]
    ).to_csv(BASE / "sector.csv", index=False)
    r.to_csv(BASE / "sector_draws.csv", index=False)


def report(scope, panel):
    s = pd.read_parquet(BASE / f"{scope}.parquet").sort_values(["day", "code"])
    arms = (
        ["rank", "reg", "mom", "rev"]
        if scope == "long"
        else ["rank", "text", "prior", "mom", "rev"]
    )
    if scope == "recent":
        long = pd.read_parquet(BASE / "long.parquet")[["day", "code", "rank"]].rename(
            columns={"rank": "extended"}
        )
        s = s.merge(long, how="left", on=["day", "code"], validate="1:1")
        assert s.extended.notna().all()
        arms.append("extended")
    stats = []
    days = []
    for arm in arms:
        d = rank_metrics(s, arm)
        days.append(d)
        for period, g in [("all", d), *d.groupby(d.day.str[:4]), *d.groupby("quarter")]:
            stats.append(summarize(g, period))
    stats = pd.DataFrame(stats)
    daily = pd.concat(days)
    daily.to_csv(BASE / f"{scope}_daily.csv", index=False, float_format="%.10g")
    stats.to_csv(BASE / f"{scope}_ic.csv", index=False)
    print(
        stats[
            (stats.period == "all")
            | ((stats.arm == "rank") & ~stats.period.str.contains("Q"))
        ][
            [
                "period",
                "arm",
                "days",
                "pairs",
                "ic",
                "lower10",
                "upper10",
                "positive",
                "top",
                "top_lo",
                "top_hi",
                "spread",
            ]
        ].to_string(index=False),
        flush=True,
    )
    if scope == "recent":
        ic = daily.pivot(index="day", columns="arm", values="ic")
        diff = ic.text - ic["rank"]
        pd.DataFrame(
            [
                {
                    "change": diff.mean(),
                    "low": interval(diff)[0],
                    "high": interval(diff)[1],
                    "filled": s.imputed.sum(),
                }
            ]
        ).to_csv(BASE / "text_delta.csv", index=False)
    if scope == "long":
        sector_test(s, panel)
    runs = []
    picks = []
    paths = []
    sims = []
    paired = []
    years = []
    for phase in range(5):
        t, r, c, l = replay(panel, s, arms, phase)
        runs.append(
            t.reset_index().assign(
                phase=phase,
                first=c.index[0],
                last=c.index[-1],
                cycles=(len(c) - 1) // 5,
                index_ret=c["index"].iat[-1] - 1,
            )
        )
        sims.append(r.assign(phase=phase, replica=np.arange(len(r))))
        paths.append(c.reset_index().assign(phase=phase))
        picks.append(l.assign(phase=phase))
        ret = c.drop(columns="weight").pct_change()
        ret.iloc[0] = c.drop(columns="weight").iloc[0] - 1
        for year, g in ret.groupby(ret.index.str[:4]):
            years.append(
                dict(
                    phase=phase,
                    year=year,
                    **((1 + g).prod() - 1).drop(["p05", "p95"]).to_dict(),
                )
            )
        for model, against in [
            ("rank", "random"),
            ("rank", "equal"),
            ("rank", "hold"),
            ("selected_gross", "matched_gross"),
        ]:
            delta = c[model].iat[-1] - c[against].iat[-1]
            lo, hi = interval(ret[[model, against]], 10, True)
            paired.append(
                {
                    "phase": phase,
                    "model": model,
                    "against": against,
                    "delta": delta,
                    "low": lo,
                    "high": hi,
                }
            )
    a = pd.concat(runs)
    for name, tbl in [
        ("runs", a),
        ("curves", pd.concat(paths)),
        ("random", pd.concat(sims)),
        ("ledger", pd.concat(picks)),
        ("paired", pd.DataFrame(paired)),
        ("years", pd.DataFrame(years)),
    ]:
        tbl.to_csv(
            BASE / (f"{scope}_{name}.csv" + (".gz" if name == "ledger" else "")),
            index=False,
            compression={"method": "gzip", "mtime": 0} if name == "ledger" else None,
        )
    print(
        a.loc[
            (a.phase == 0) | (a.arm == "rank"),
            ["arm", "phase", "ret", "exposure", "drawdown", "percentile", "residual"],
        ].to_string(index=False),
        flush=True,
    )
    print(pd.DataFrame(years).query("phase==0").to_string(index=False), flush=True)


if __name__ == "__main__":
    if "--replay-only" not in sys.argv:
        train()
    panel = pd.read_parquet(BASE / "panel.parquet")
    for scope in ["long", "recent"]:
        report(scope, panel)
