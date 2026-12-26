"""Independent small fixtures and reconstructions from the saved results."""

import json

from scipy.stats import spearmanr

from ledger import INITIAL, Ledger, targets
from models import BASE, np, pd


def fixtures():
    # A target fails at an up limit, the other is unsellable twice then resumes.
    book = Ledger(["case"], np.array(["000001", "688001"]), 1)

    def step(t, a, b, sell=False, orders=None):
        op = np.array([a, b])
        book.step(
            str(t),
            str(t - 1),
            op,
            np.array([10.0, 10.0]),
            np.nan_to_num(op, nan=10.0),
            sell,
            orders,
        )

    step(1, 11.0, 11.0, orders=np.ones((1, 2), bool))
    assert book.qty[0, 0] == 0 and book.qty[0, 1] >= 200
    step(2, 10.0, np.nan, True)
    step(3, 10.0, 8.0)
    assert book.pending[0, 1] and book.sell_blocks[0] == 2
    step(4, 10.0, 10.0)
    assert not book.qty.any() and book.cash[0] < INITIAL
    eligible = np.ones(15, bool)
    eligible[4] = False
    a = targets([np.ones(15)], eligible, np.random.default_rng(4))
    assert (
        not a[:, 4].any() and a[0, 0] and not a[0, -1] and (a.sum(axis=1) == 10).all()
    )


def audit(scope, p):
    scores = pd.read_parquet(BASE / f"{scope}.parquet")
    available = p[p.eligible & p.day.between(scores.day.min(), scores.day.max())]
    keys = ["day", "code"]
    assert scores.set_index(keys).index.equals(available.set_index(keys).index)
    days = p.day.unique()
    bars = p.pivot(index="day", columns="code", values="open")
    mark = bars.fillna(
        p.pivot(index="day", columns="code", values="close").ffill().shift()
    )
    truth = (
        (bars.shift(-6) / bars.shift(-1) - 1)
        .stack()
        .reindex(scores.set_index(keys).index)
    )
    np.testing.assert_allclose(truth, scores.forward, equal_nan=True)
    ic = pd.read_csv(BASE / f"{scope}_daily.csv").query('arm=="rank"').set_index("day")
    for day, g in scores.dropna(subset=["forward"]).groupby("day"):
        assert abs(spearmanr(g["rank"], g.forward).statistic - ic.at[day, "ic"]) < 1e-9
    tx = pd.read_csv(BASE / f"{scope}_ledger.csv.gz", dtype={"code": str})
    fills = tx[~tx.blocked].copy()
    assert (tx.blocked == (tx.qty == 0)).all() and (fills.qty % 100 == 0).all()
    assert (np.searchsorted(days, tx.day) == np.searchsorted(days, tx.signal) + 1).all()
    opening = bars.stack().reindex(fills.set_index(keys).index).to_numpy()
    buy = fills.side.eq("BUY")
    np.testing.assert_allclose(fills.price, opening * np.where(buy, 1.001, 0.999))
    fees = fills.price * fills.qty
    np.testing.assert_allclose(
        fills.fee,
        np.maximum(fees * 0.00025, 5) + fees * np.where(buy, 0.00001, 0.00051),
    )
    fills["shares"] = np.where(buy, fills.qty, -fills.qty)
    fills["flow"] = -fills.shares * fills.price - fills.fee
    holding = fills.groupby(["phase", "arm", "code"]).shares.cumsum()
    assert (holding >= 0).all()
    curves = pd.read_csv(BASE / f"{scope}_curves.csv")
    runs = pd.read_csv(BASE / f"{scope}_runs.csv")
    rnd = pd.read_csv(BASE / f"{scope}_random.csv")
    count = 0
    for (phase, arm), g in fills.groupby(["phase", "arm"]):
        c = curves[curves.phase == phase].set_index("day")
        shares = (
            g.pivot_table(index="day", columns="code", values="shares", aggfunc="sum")
            .reindex(c.index)
            .fillna(0)
            .cumsum()
        )
        cash = (
            INITIAL
            + g.groupby("day").flow.sum().reindex(c.index, fill_value=0).cumsum()
        )
        nav = (
            cash + (shares * mark.loc[c.index, shares.columns]).sum(axis=1)
        ) / INITIAL
        np.testing.assert_allclose(nav, c[arm], atol=1e-10, rtol=0)
        assert (cash >= 0).all()
        count += len(c)
    top = (
        scores.sort_values(["day", "rank", "code"], ascending=[True, False, True])
        .groupby("day")
        .head(10)
    )
    top = top.groupby("day").code.agg(set).to_dict()
    for (phase, sig), orders in tx[(tx.arm == "rank") & tx.side.eq("BUY")].groupby(
        ["phase", "signal"]
    ):
        assert set(orders.code) == top[sig] and len(orders) == 10
    for phase, c in curves.groupby("phase"):
        a = runs[runs.phase == phase].set_index("arm")
        r = rnd[rnd.phase == phase]
        assert (
            len(r) == 1000
            and (r.ret < c["rank"].iloc[-1] - 1).mean() == a.loc["rank", "percentile"]
        )
        assert np.isclose(c.random.iloc[-1] - 1, r.ret.mean())
    return {
        "scored": len(scores),
        "ic_days": len(ic),
        "tickets": len(tx),
        "filled": len(fills),
        "reconciled_navs": count,
    }


def main():
    fixtures()
    f = pd.read_csv(BASE / "folds.csv")
    assert (
        (f.mature < f["first"]).all() and (f["last"] < f.mature).all() and len(f) == 15
    )
    p = pd.read_parquet(BASE / "panel.parquet")
    s = {scope: audit(scope, p) for scope in ["long", "recent"]}
    sector = pd.read_csv(BASE / "sector_draws.csv")
    primary = pd.read_csv(BASE / "long_runs.csv").iloc[0]
    assert len(sector) == 1000 and np.isclose(
        sector.ret.mean() + pd.read_csv(BASE / "sector.csv").net_delta.iloc[0],
        primary.ret,
    )
    print(s)
    (BASE / "checks.json").write_text(json.dumps(s, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
