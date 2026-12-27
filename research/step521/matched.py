"""Post-hoc random ten-stock controls with the same industry slots and retention."""

from portfolio import ARMS, RANDOM, Book
from signal_model import BASE, ROOT, interval, np, pd


def match(available, groups, counts, retained, prev, rng):
    picks = np.zeros_like(prev)
    for sector, group in groups.items():
        n = counts.get(sector, 0)
        if not n:
            continue
        keep = retained.get(sector, 0)
        pool = group[available[group]]
        old = prev[:, pool]
        # Keep exactly the same number of names where feasible. Forced exits
        # when the random incumbent becomes ineligible are never backdated.
        score = rng.random(old.shape)
        old_order = np.argsort(np.argsort(score + old * 2, axis=1), axis=1)
        locked = old & (old_order >= len(pool) - keep)
        order = np.argsort(score - 2 * old + 4 * locked, axis=1)[:, -n:]
        picks[np.arange(len(prev))[:, None], pool[order]] = True
        assert np.all(picks[:, group].sum(axis=1) == n)
    assert np.all(picks.sum(axis=1) == 10)
    return picks


def main():
    p = pd.read_parquet(BASE / "panel.parquet")
    days = np.sort(p.day.unique())
    codes = np.sort(p.code.unique())
    sectors = (
        p.drop_duplicates("code").set_index("code").loc[codes, "sector"].to_numpy()
    )
    groups = {v: np.flatnonzero(sectors == v) for v in np.unique(sectors)}

    def mat(key):
        return p.pivot(index="day", columns="code", values=key).loc[days, codes]

    op = mat("open").to_numpy()
    prev = mat("close").ffill().shift().to_numpy()
    available = mat("eligible").to_numpy()
    marks = np.where(np.isfinite(op), op, prev)
    targets = pd.read_csv(ROOT / "targets.csv.gz", dtype={"code": str}).query(
        'phase==0 and arm=="buffer"'
    )
    signals = {
        day: (
            g.groupby("sector").size().to_dict(),
            g.groupby("sector").retained.sum().to_dict(),
        )
        for day, g in targets.groupby("signal")
    }
    c = pd.read_csv(ROOT / "curves.csv").query("phase==0").set_index("day")
    rng = np.random.default_rng(52101)
    b = Book(codes, RANDOM)
    b.full[:] = False
    # No transaction dump for these stochastic replicates.
    b.rows = []
    last = b.q > 0
    drift = 0
    for i in np.searchsorted(days, c.index):
        w = None
        if days[i - 1] in signals:
            count, retained = signals[days[i - 1]]
            picks = match(available[i - 1], groups, count, retained, last, rng)
            drift += int(
                (np.count_nonzero(picks & last, axis=1) != sum(retained.values())).sum()
            )
            last = picks
            w = picks.astype(float) / 10
        bench = (
            np.array([available[i - 1, g].sum() for g in groups.values()])
            / available[i - 1].sum()
        )
        b.step(
            days[i],
            days[i - 1],
            op[i],
            prev[i],
            marks[i],
            w,
            days[i] == c.index[-1],
            list(groups.values()),
            bench,
        )
        b.rows.clear()
    r = b.summary()
    r.to_csv(ROOT / "matched_random.csv", index=False)
    mean = np.mean(b.path, axis=1)
    curves = c[["buffer"]].assign(matched=mean)
    curves.to_csv(ROOT / "matched_path.csv")
    ret = curves.pct_change()
    ret.iloc[0] = curves.iloc[0] - 1
    lo, hi = interval(ret, 10, True)
    assert len(ARMS) < RANDOM
    result = {
        "replicas": RANDOM,
        "cycles": len(signals),
        "unmatched": drift,
        "random": r.ret.mean(),
        "turn": r.turn.mean(),
        "weight": r.weight.mean(),
        "pct": (r.ret < c.buffer.iloc[-1] - 1).mean(),
        "delta": c.buffer.iloc[-1] - mean[-1],
        "low": lo,
        "high": hi,
    }
    print(result)
    pd.DataFrame([result]).to_csv(ROOT / "matched.csv", index=False)


if __name__ == "__main__":
    main()
