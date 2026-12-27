"""Targets at close, fills at the next open. All accounts long-only."""

from signal_model import BASE, ROOT, np, pd  # isort: skip
from ledger import BUDGET, INITIAL, SLIP, costs, rules  # isort: skip

ARMS = [
    "full",
    "net",
    "buffer",
    "top13",
    "peer_old",
    "peer_old_buf",
    "peer_full",
    "peer",
    "peer_buf",
]
RANDOM = 1000


def choose(score, pool, last, k, keep):
    order = pool[np.argsort(-score[pool], kind="stable")]
    held = order[:keep][last[order[:keep]]]
    add = order[:k][~np.isin(order[:k], held)]
    result = np.r_[held, add][:k]
    assert len(result) == k
    return result


def decide(scores, eligible, sectors, last, rng):
    # desired is a fraction of the equity budget. last holds prior *targets*.
    universe = np.flatnonzero(eligible)
    assert np.isfinite(scores[:, universe]).all()
    w = np.zeros_like(last, dtype=float)
    old, new = scores
    for arm, k, keep in [(0, 10, 0), (1, 10, 0), (2, 10, 20), (3, 13, 0)]:
        w[arm, choose(old, universe, last[arm], k, keep)] = 1 / k
    rnd = w[len(ARMS) :]
    for group in sectors:
        inds = group[eligible[group]]
        assert len(inds) >= 2
        proportion = len(inds) / len(universe)
        for j in range(4, 9):
            idx = choose(
                old if j < 6 else new, inds, last[j], 1, 2 if j in (5, 8) else 0
            )[0]
            w[j, idx] = proportion
        if len(rnd):
            prev = last[len(ARMS) :, inds]
            switch = not last[8, idx]
            keys = rng.random(prev.shape)
            # Same switch schedule, unless the random incumbent became ineligible.
            keys[prev] = -1 if switch else 2
            rnd[np.arange(len(rnd)), inds[keys.argmax(axis=1)]] = proportion
    assert np.allclose(w.sum(axis=1), 1)
    assert ((w[4:] > 0).sum(axis=1) == 13).all()
    return w


class Book:
    def __init__(self, codes, n, free=False):
        self.slippage = 0.0 if free else SLIP
        self.fee_fn = (lambda money, sale: np.zeros_like(money)) if free else costs
        self.codes = codes
        self.limit, self.minimum = rules(codes)
        self.full = np.zeros(n, bool)
        self.full[[0, 6]] = True
        self.q = np.zeros((n, len(codes)), np.int64)
        self.due = np.zeros_like(self.q)
        self.cash = np.full(n, INITIAL)
        self.path = []
        self.risk = []
        self.rows = []
        self.fees = np.zeros(n)
        self.impact = np.zeros(n)
        self.turn = np.zeros(n)
        self.blocks = np.zeros(n, int)
        self.buys = np.zeros(n, int)
        self.costdays = []
        self.industry_gap = []

    def fill(self, day, signal, order, price, valid, buy, nav):
        lots = np.where(valid, order, 0)
        if buy:
            cash_need = (lots * price + self.fee_fn(lots * price, False)).sum(axis=1)
            scale = np.minimum(1, self.cash / np.maximum(1, cash_need) * 0.9999)
            lots = (np.floor(lots / 100 * scale[:, None]) * 100).astype(np.int64)
            lots = np.where(lots >= self.minimum, lots, 0)
        money = lots * price
        fee = self.fee_fn(money, not buy)
        sign = 1 if buy else -1
        slip = money * self.slippage / (1 + sign * self.slippage)
        self.q += sign * lots
        self.cash -= (sign * money + fee).sum(axis=1)
        self.fees += fee.sum(axis=1)
        self.impact += slip.sum(axis=1)
        self.turn += money.sum(axis=1) / nav / 2
        self.blocks += ((order > 0) & (lots == 0)).sum(axis=1)
        if buy:
            self.buys += (lots > 0).sum(axis=1)
        for a, j in zip(*np.nonzero(order[: len(ARMS)])):
            self.rows.append(
                (
                    ARMS[a],
                    day,
                    signal,
                    self.codes[j],
                    "BUY" if buy else "SELL",
                    order[a, j],
                    lots[a, j],
                    price[j] if lots[a, j] else None,
                    fee[a, j],
                    slip[a, j],
                )
            )
        return lots

    def step(self, day, signal, op, prev, mark, w, end, groups, benchmark):
        available = np.isfinite(op) & (op > 0) & np.isfinite(prev)
        can_buy = available & (op < np.round(prev * (1 + self.limit), 2) - 0.005)
        can_sell = available & (op > np.round(prev * (1 - self.limit), 2) + 0.005)
        ask = np.nan_to_num(op) * (1 + self.slippage)
        bid = np.nan_to_num(op) * (1 - self.slippage)
        nav = self.cash + (self.q * mark).sum(axis=1)
        before = self.fees + self.impact
        if end:
            self.due = self.q.copy()
        if w is not None:
            # Net trades use the same target notionals at the open, before trading costs.
            target = (
                np.floor(nav[:, None] * BUDGET * w / mark / (1 + self.slippage) / 100)
                * 100
            ).astype(np.int64)
            target[target < self.minimum] = 0
            self.due = np.maximum(0, self.q - target)
            self.due[self.full] = self.q[self.full]
        if self.due.any():
            self.due -= self.fill(day, signal, self.due, bid, can_sell, False, nav)
        if w is not None:
            # Reproduce 5.2 forced liquidation arms exactly, including frozen positions.
            frozen = (self.q[self.full] * mark).sum(axis=1)
            budget = np.maximum(0, (self.cash[self.full] + frozen) * BUDGET - frozen)
            target[self.full] = (
                np.floor(
                    budget[:, None]
                    * w[self.full]
                    / np.where(available, ask, np.inf)
                    / 100
                )
                * 100
            ).astype(np.int64)
            target[self.full] = np.where(self.q[self.full] > 0, 0, target[self.full])
            buy = np.maximum(0, target - self.q)
            self.fill(day, signal, buy, ask, can_buy, True, nav)
        assert self.cash.min() >= 0 and self.q.min() >= 0 and (self.due <= self.q).all()
        risky = (self.q * mark).sum(axis=1)
        value = self.cash + risky
        friction = self.fees + self.impact - before
        np.testing.assert_allclose(value, nav - friction, rtol=1e-11)
        self.path.append(value / INITIAL)
        self.risk.append(risky / value)
        self.costdays.append(friction / INITIAL)
        if w is not None:
            alloc = np.array(
                [(self.q[:, g] * mark[g]).sum(axis=1) / value for g in groups]
            )
            self.industry_gap.append(
                abs(alloc - benchmark[:, None] * BUDGET).sum(axis=0)
            )

    def summary(self):
        nav = np.asarray(self.path)
        draw = 1 - nav / np.maximum.accumulate(np.maximum(nav, 1), axis=0)
        gross = np.prod(
            (nav + np.array(self.costdays))
            / np.vstack([np.ones(len(self.cash)), nav[:-1]]),
            axis=0,
        )
        return pd.DataFrame(
            {
                "ret": nav[-1] - 1,
                "drawdown": draw.max(axis=0),
                "weight": np.mean(self.risk[:-1], axis=0),
                "turn": self.turn / len(self.industry_gap),
                "fees": self.fees / INITIAL,
                "slip": self.impact / INITIAL,
                "cost": (self.fees + self.impact) / INITIAL,
                "buys": self.buys,
                "blocked": self.blocks,
                "residual": (self.q > 0).sum(axis=1),
                "gross_proxy": gross - 1,
                "gap": np.mean(self.industry_gap, axis=0),
            }
        )


def simulate(panel, scores, phase, random=True, free=False):
    days = np.sort(panel.day.unique())
    codes = np.sort(panel.code.unique())
    sectors = (
        panel.drop_duplicates("code").set_index("code").loc[codes, "sector"].to_numpy()
    )
    groups = [np.flatnonzero(sectors == k) for k in np.unique(sectors)]

    def matrix(p, k):
        return p.pivot(index="day", columns="code", values=k).reindex(
            index=days, columns=codes
        )

    o = matrix(panel, "open").to_numpy()
    prev = matrix(panel, "close").ffill().shift().to_numpy()
    mark = np.where(np.isfinite(o), o, prev)
    eligible = matrix(panel, "eligible").to_numpy()
    inputs = np.stack([matrix(scores, k).to_numpy() for k in ["old", "new"]], axis=1)
    starts = np.searchsorted(days, np.sort(scores.day.unique()))
    starts = starts[starts + 6 < len(days)][phase::5]
    dates = days[starts[0] + 1 : starts[-1] + 7]
    n = len(ARMS) + (RANDOM if phase == 0 and random else 0)
    b = Book(codes, n, free=free)
    rng = np.random.default_rng(521)
    signals = set(starts)
    last = b.q > 0
    picks = []
    for i in range(starts[0] + 1, starts[-1] + 7):
        w = None
        if i - 1 in signals:
            w = decide(inputs[i - 1], eligible[i - 1], groups, last, rng)
            for a, j in zip(*np.nonzero(w[: len(ARMS)])):
                picks.append(
                    (
                        ARMS[a],
                        days[i - 1],
                        days[i],
                        codes[j],
                        sectors[j],
                        BUDGET * w[a, j],
                        last[a, j],
                    )
                )
            last = w > 0
        benchmark = (
            np.array([eligible[i - 1, g].sum() for g in groups]) / eligible[i - 1].sum()
        )
        b.step(
            days[i],
            days[i - 1],
            o[i],
            prev[i],
            mark[i],
            w,
            i == starts[-1] + 6,
            groups,
            benchmark,
        )
    data = b.summary()
    curves = pd.DataFrame(np.array(b.path)[:, : len(ARMS)], columns=ARMS, index=dates)
    ref = pd.read_csv(BASE / "long_curves.csv").query("phase==@phase").set_index("day")
    assert list(ref.index) == list(dates)
    if not free:
        np.testing.assert_allclose(curves.full, ref["rank"], rtol=0, atol=1e-11)
    curves["hold"] = ref.hold
    curves["index"] = ref["index"]
    if n > len(ARMS):
        data.iloc[len(ARMS) :].to_csv(ROOT / "random.csv", index=False)
        curves["random"] = np.array(b.path)[:, len(ARMS) :].mean(axis=1)
    curves.index.name = "day"
    summary = data.iloc[: len(ARMS)].set_axis(ARMS)
    summary.index.name = "arm"
    trades = pd.DataFrame(
        b.rows,
        columns=[
            "arm",
            "day",
            "signal",
            "code",
            "side",
            "order",
            "qty",
            "price",
            "fee",
            "slip",
        ],
    )
    choices = pd.DataFrame(
        picks, columns=["arm", "signal", "day", "code", "sector", "target", "retained"]
    )
    return summary.reset_index(), curves.reset_index(), trades, choices
