"""Daily open ledger. Many ten-name accounts share one quote matrix."""

from models import BASE, SEED, np, pd

INITIAL = 100_000_000.0
BUDGET = 0.95
SLIP = 0.001
K = 10
N = 1000


def targets(scores, eligible, rng):
    universe = np.flatnonzero(eligible)
    assert len(universe) > K
    a = np.zeros((len(scores) + N, len(eligible)), bool)
    for j, x in enumerate(scores):
        assert np.isfinite(x[universe]).all()
        chosen = universe[np.argsort(-x[universe], kind="stable")[:K]]
        a[j, chosen] = True
    # Select by iid random keys without replacement. All samples pre-fill.
    picks = np.argpartition(rng.random((N, len(universe))), K - 1, axis=1)[:, :K]
    a[len(scores) :][np.arange(N)[:, None], universe[picks]] = True
    assert (a.sum(axis=1) == K).all()
    return a


def rules(codes):
    return (
        np.array([0.20 if c.startswith(("30", "68")) else 0.10 for c in codes]),
        np.array([200 if c.startswith("68") else 100 for c in codes]),
    )


def costs(money, sale):
    return np.where(
        money > 0,
        np.maximum(5.0, money * 0.00025) + money * (0.00001 + 0.0005 * sale),
        0.0,
    )


class Ledger:
    def __init__(self, names, codes, n):
        self.names = names
        self.codes = codes
        self.limits, self.minimum = rules(codes)
        self.cash = np.full(n, INITIAL)
        self.qty = np.zeros((n, len(codes)), np.int64)
        self.pending = np.zeros_like(self.qty, bool)
        self.fees = np.zeros(n)
        self.slip = np.zeros(n)
        self.buy_blocks = np.zeros(n, int)
        self.sell_blocks = np.zeros(n, int)
        self.buys = np.zeros(n, int)
        self.trades = []
        self.path = []
        self.weights = []

    def record(self, day, signal, side, intent, qty, price, fee):
        for i, j in zip(*np.nonzero(intent[: len(self.names)])):
            self.trades.append(
                {
                    "arm": self.names[i],
                    "day": day,
                    "signal": signal,
                    "side": side,
                    "code": self.codes[j],
                    "qty": qty[i, j],
                    "price": price[j] if qty[i, j] else None,
                    "fee": fee[i, j],
                    "blocked": not qty[i, j],
                }
            )

    def step(self, day, signal, op, prev, mark, sell, desired=None):
        good = np.isfinite(op) & (op > 0) & np.isfinite(prev)
        bid = np.nan_to_num(op) * (1 - SLIP)
        ask = np.nan_to_num(op) * (1 + SLIP)
        if sell:
            self.pending |= self.qty > 0
        if self.pending.any():
            can = good & (op > np.round(prev * (1 - self.limits), 2) + 0.005)
            sold = np.where(self.pending & can, self.qty, 0)
            m = sold * bid
            fee = costs(m, True)
            self.record(day, signal, "SELL", self.pending, sold, bid, fee)
            self.cash += (m - fee).sum(axis=1)
            self.qty -= sold
            self.fees += fee.sum(axis=1)
            self.slip += m.sum(axis=1) * SLIP / (1 - SLIP)
            self.pending &= self.qty > 0
            self.sell_blocks += self.pending.sum(axis=1)
        if desired is not None:
            # Frozen holdings consume risk budget first. No backfill for blocked names.
            held = (self.qty * mark).sum(axis=1)
            budget = np.maximum(0, (self.cash + held) * BUDGET - held)
            per = budget / np.maximum(1, desired.sum(axis=1))
            can = good & (op < np.round(prev * (1 + self.limits), 2) - 0.005)
            lot = (
                np.floor(per[:, None] / np.where(can, ask, np.inf) / 100).astype(
                    np.int64
                )
                * 100
            )
            buy = np.where(desired & (self.qty == 0) & (lot >= self.minimum), lot, 0)
            m = buy * ask
            fee = costs(m, False)
            self.record(day, signal, "BUY", desired, buy, ask, fee)
            self.cash -= (m + fee).sum(axis=1)
            self.qty += buy
            self.fees += fee.sum(axis=1)
            self.slip += m.sum(axis=1) * SLIP / (1 + SLIP)
            self.buys += (buy > 0).sum(axis=1)
            self.buy_blocks += (desired & (buy == 0)).sum(axis=1)
        assert self.cash.min() >= 0 and self.qty.min() >= 0
        risky = (self.qty * mark).sum(axis=1)
        self.path.append((self.cash + risky) / INITIAL)
        self.weights.append(risky / (self.cash + risky))

    def summary(self):
        nav = np.vstack(self.path)
        hi = np.maximum.accumulate(np.maximum(nav, 1), axis=0)
        return pd.DataFrame(
            {
                "ret": nav[-1] - 1,
                "drawdown": (1 - nav / hi).max(axis=0),
                "exposure": np.mean(self.weights[:-1], axis=0),
                "cost": (self.fees + self.slip) / INITIAL,
                "buys": self.buys,
                "buy_blocks": self.buy_blocks,
                "sell_blocks": self.sell_blocks,
                "residual": (self.qty > 0).sum(axis=1),
            }
        )


def replay(panel, scores, arms, phase=0, sector_control=False):
    days = np.sort(panel.day.unique())
    codes = np.sort(panel.code.unique())

    def mat(k):
        return panel.pivot(index="day", columns="code", values=k).loc[days, codes]

    sectors = (
        panel.drop_duplicates("code").set_index("code").loc[codes, "sector"].to_numpy()
    )
    opening = mat("open").to_numpy()
    prev = mat("close").ffill().shift().to_numpy()
    mark = np.where(np.isfinite(opening), opening, prev)
    elig = mat("eligible").to_numpy()
    score_days = np.sort(scores.day.unique())
    starts = np.searchsorted(days, score_days)
    assert np.all(np.diff(starts) == 1)
    start = starts[starts + 6 < len(days)][phase::5]
    inputs = [
        scores.pivot(index="day", columns="code", values=k)
        .reindex(index=days, columns=codes)
        .to_numpy()
        for k in arms
    ]
    dates = days[start[0] + 1 : start[-1] + 7]
    sig = set(start)
    rng = np.random.default_rng(SEED + phase)
    a = Ledger(arms, codes, len(arms) + N)
    b = Ledger(["equal", "hold"], codes, 2)
    base = pd.read_csv(BASE / "index.csv", index_col=0).loc[dates, "open"].to_numpy()
    first = elig[start[0]]
    for j, i in enumerate(range(start[0] + 1, start[-1] + 7)):
        trade = i - 1 in sig
        end = i == start[-1] + 6
        args = (days[i], days[i - 1], opening[i], prev[i], mark[i])
        orders = (
            targets([v[i - 1] for v in inputs], elig[i - 1], rng) if trade else None
        )
        if sector_control and trade:
            # Match target industry counts, before the opening fill. Reuse the ledger unchanged.
            orders[len(arms) :] = False
            for sector in np.unique(sectors[orders[0]]):
                group = np.flatnonzero(elig[i - 1] & (sectors == sector))
                count = orders[0, group].sum()
                draws = np.argpartition(rng.random((N, len(group))), count - 1, axis=1)[
                    :, :count
                ]
                orders[len(arms) :][np.arange(N)[:, None], group[draws]] = True
                assert (orders[len(arms) :, group].sum(axis=1) == count).all()
            assert (orders.sum(axis=1) == K).all()
        a.step(*args, trade or end, orders)
        # Liquidate hold only on final date.
        if trade and j:
            b.pending[0] |= b.qty[0] > 0
        desired = None
        if trade:
            desired = np.array([elig[i - 1], first if not j else np.zeros_like(first)])
        b.step(*args, end, desired)
    h = a.summary()
    random = h.iloc[len(arms) :].reset_index(drop=True)
    summary = pd.concat([h.iloc[: len(arms)], b.summary()], ignore_index=True).set_axis(
        arms + b.names
    )
    summary.loc["random"] = random.mean()
    summary["percentile"] = [
        float((random.ret < v).mean()) if k != "random" else np.nan
        for k, v in summary.ret.items()
    ]
    curves = pd.DataFrame(np.array(a.path)[:, : len(arms)], index=dates, columns=arms)
    curves[b.names] = np.array(b.path)
    sims = np.array(a.path)[:, len(arms) :]
    curves["random"] = sims.mean(axis=1)
    curves["p05"], curves["p95"] = np.quantile(sims, [0.05, 0.95], axis=1)
    curves["index"] = base / base[0]
    assert len(dates) == len(start) * 5 + 1
    assert ((h.buys + h.buy_blocks) == len(start) * K).all()
    # Daily, gross, same actual risky fraction at each open. No extra cash return.
    # Use last observed mark through missing quotes; use the signal-day pool for each block.
    marks = mark[start[0] + 1 : start[-1] + 7]
    gross = marks[1:] / marks[:-1] - 1
    sets = np.repeat(elig[start], 5, axis=0)
    ref = np.where(sets, gross, 0).sum(axis=1) / sets.sum(axis=1)
    weighted = np.array(a.weights)[:-1, 0] * ref
    curves["matched_gross"] = np.r_[1, np.cumprod(1 + weighted)]
    # Estimate exact gross on actual pre-cost opening capital using ledger trades.
    ledger = pd.DataFrame(a.trades + b.trades)
    tx = ledger[(ledger.arm == "rank") & ~ledger.blocked].copy()
    tx["friction"] = tx.fee + tx.qty * tx.price * SLIP / np.where(
        tx.side.eq("BUY"), 1 + SLIP, 1 - SLIP
    )
    cost = (
        tx.groupby("day").friction.sum().reindex(dates, fill_value=0).to_numpy()
        / INITIAL
    )
    nav = curves["rank"].to_numpy()
    assert np.isclose(cost.sum(), summary.loc["rank", "cost"])
    curves["selected_gross"] = np.r_[1, np.cumprod((nav[1:] + cost[1:]) / nav[:-1])]
    curves["weight"] = np.array(a.weights)[:, 0]
    assert np.isclose(nav[0] + cost[0], 1)
    curves.index.name = "day"
    summary.index.name = "arm"
    return summary, random, curves, ledger
