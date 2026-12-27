"""Validate clocks, actual selection membership, fees and cash independently."""

import json

from portfolio import ARMS, BUDGET, INITIAL, SLIP, Book
from signal_model import BASE, ROOT, np, pd


def small():
    b = Book(np.array(["000001", "688001"]), len(ARMS))
    w = np.tile([0.5, 0.5], (len(ARMS), 1))

    def run(t, a, z, target):
        o = np.array([a, z])
        b.step(
            str(t),
            str(t - 1),
            o,
            np.array([10.0, 10.0]),
            np.nan_to_num(o, nan=10.0),
            target,
            False,
            [np.arange(2)],
            np.ones(1),
        )

    run(1, 10.0, 12.0, w)
    assert b.q[1, 0] > 0 and b.q[1, 1] == 0
    run(2, 9.0, 10.0, np.tile([0.0, 1.0], (len(ARMS), 1)))
    assert b.due[1, 0] > 0 and b.cash.min() >= 0
    run(3, np.nan, 10.0, None)
    assert b.due[1, 0] > 0
    run(4, 10.0, 10.0, None)
    assert b.q[1, 0] == 0 and not b.due.any()


def verify():
    small()
    panel = pd.read_parquet(BASE / "panel.parquet")
    f = pd.read_csv(ROOT / "folds.csv")
    assert len(f) == 12 and (f.exit < f["first"]).all()
    scores = pd.read_parquet(ROOT / "scores.parquet")
    assert (scores.groupby(["day", "sector"]).size() >= 2).all()
    days = panel.day.unique()
    keys = ["day", "code"]
    op = panel.pivot(index="day", columns="code", values="open")
    marks = op.fillna(
        panel.pivot(index="day", columns="code", values="close").ffill().shift()
    )
    picks = pd.read_csv(ROOT / "targets.csv.gz", dtype={"code": str})
    dates = scores.day.unique()
    signal = np.searchsorted(days, dates)
    valid = days[signal[signal + 6 < len(days)]]
    assert (
        np.searchsorted(days, picks.signal) + 1 == np.searchsorted(days, picks.day)
    ).all()
    assert not picks.duplicated(["phase", "arm", "signal", "code"]).any()
    pdays = scores[scores.day.isin(valid)].copy()
    flags = pdays.groupby("day").sector.transform("size")
    group = pdays.groupby(["day", "sector"])
    pdays["weight"] = group.code.transform("size") / flags * BUDGET
    pdays["overall"] = pdays.groupby("day").old.rank(ascending=False, method="first")
    for m in ("old", "new"):
        pdays[m] = group[m].rank(ascending=False, method="first")
    p = picks.merge(
        pdays.rename(columns={"day": "signal"}),
        on=["signal", "code", "sector"],
        validate="m:1",
        how="left",
    )
    assert p.weight.notna().all()
    for (phase, arm), g in p.groupby(["phase", "arm"]):
        assert np.array_equal(g.signal.unique(), valid[phase::5])
        np.testing.assert_allclose(g.groupby("signal").target.sum(), BUDGET)
        peer = arm.startswith("peer")
        if peer:
            assert g.groupby(["signal", "sector"]).size().eq(1).all()
            np.testing.assert_allclose(g.target, g.weight)
        rank = g["old" if arm.startswith("peer_old") else "new"] if peer else g.overall
        k = 1 if peer else 13 if arm == "top13" else 10
        buf = arm.endswith("_buf") or arm == "buffer"
        assert (rank <= np.where(buf & g.retained, k * 2, k)).all()
        assert g.groupby("signal").size().eq(13 if peer else k).all()
    curves = pd.read_csv(ROOT / "curves.csv")
    summary = pd.read_csv(ROOT / "runs.csv")
    tx = pd.read_csv(ROOT / "trades.csv.gz", dtype={"code": str})
    assert (np.searchsorted(days, tx.day) == np.searchsorted(days, tx.signal) + 1).all()
    deals = tx[tx.qty > 0].copy()
    buys = deals.side == "BUY"
    px = op.stack().reindex(deals.set_index(keys).index).to_numpy()
    np.testing.assert_allclose(deals.price, px * np.where(buys, 1 + SLIP, 1 - SLIP))
    val = deals.price * deals.qty
    np.testing.assert_allclose(
        deals.fee, np.maximum(val * 0.00025, 5) + val * np.where(buys, 0.00001, 0.00051)
    )
    np.testing.assert_allclose(deals.slip, px * deals.qty * SLIP)
    assert (deals.qty % 100 == 0).all() and (deals.qty <= deals.order).all()
    deals["shares"] = deals.qty * np.where(buys, 1, -1)
    deals["flow"] = -deals.price * deals.shares - deals.fee
    assert (deals.groupby(["phase", "arm", "code"]).shares.cumsum() >= 0).all()
    count = 0
    for (phase, arm), g in deals.groupby(["phase", "arm"]):
        c = curves[curves.phase == phase].set_index("day")
        hold = (
            g.pivot_table(index="day", columns="code", values="shares", aggfunc="sum")
            .reindex(c.index)
            .fillna(0)
            .cumsum()
        )
        cash = (
            INITIAL
            + g.groupby("day").flow.sum().reindex(c.index, fill_value=0).cumsum()
        )
        nav = (cash + (marks.loc[c.index, hold.columns] * hold).sum(axis=1)) / INITIAL
        assert cash.min() >= 0
        np.testing.assert_allclose(nav, c[arm], atol=1e-10, rtol=0)
        row = summary[(summary.phase == phase) & (summary.arm == arm)].iloc[0]
        assert np.isclose(row.cost, (g.slip + g.fee).sum() / INITIAL)
        count += len(nav)
    rnd = pd.read_csv(ROOT / "random.csv")
    assert len(rnd) == 1000 and np.isclose(
        curves[curves.phase == 0].random.iloc[-1] - 1, rnd.ret.mean()
    )
    assert len(summary) == 45 and not summary.residual.any()
    return {
        "predictions": len(scores),
        "evaluation_pairs": int(scores.forward.notna().sum()),
        "targets": len(p),
        "transactions": len(deals),
        "nav_checks": count,
        "same_sector_percentile": float(
            (rnd.ret < summary.query('phase==0 and arm=="peer_buf"').ret.iloc[0]).mean()
        ),
    }


if __name__ == "__main__":
    result = verify()
    print(result)
    (ROOT / "checks.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
