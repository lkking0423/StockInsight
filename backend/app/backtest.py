"""Cash ledger. All dates use Asia/Shanghai, prices are adjusted proxies."""

from dataclasses import dataclass
from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from .strategy import RULE, decide, desk, snapshot

router = APIRouter(prefix="/api/v1/backtest", tags=["backtest"])
DEFAULT = dict(threshold=0.25, cap=0.60, profit=0.08, loss=0.04, slip=10)
INITIAL = 1000000.0


@dataclass
class Account:
    cash: float = INITIAL
    qty: int = 0
    spent: float = 0.0
    since: str = ""
    fees: float = 0.0
    impact: float = 0.0
    turnover: float = 0.0

    def value(self, price):
        return self.cash + self.qty * price

    def weight(self, price):
        return self.qty * price / self.value(price)

    def change(self, price):
        return self.qty * price / self.spent - 1

    def fill(self, code, prev, r, ticket, slip, free=False):
        side = ticket["action"]
        buy = side == "BUY"
        if side == "HOLD":
            return None
        op = r["open"]
        limit = 0.20 if code.startswith("30") else 0.10
        blocked = None
        if r["day"] <= prev["day"]:
            blocked = "非下一交易日"
        elif not buy and not self.qty:
            blocked = "无可卖持仓"
        elif not buy and self.since >= r["day"]:
            blocked = "T+1 锁定"
        elif buy and self.qty:
            blocked = "不重复加仓"
        elif op <= 0:
            blocked = "无开盘报价"
        elif buy and op >= round(prev["close"] * (1 + limit), 2) - 0.005:
            blocked = "开盘涨停"
        elif not buy and op <= round(prev["close"] * (1 - limit), 2) + 0.005:
            blocked = "开盘跌停"
        tx = dict(
            side=side,
            signal=prev["day"],
            day=r["day"],
            reason=ticket["reason"],
            open=op,
        )
        if blocked:
            return dict(**tx, blocked=blocked)
        price = op * (1 + (1 if buy else -1) * (0 if free else slip / 10000))
        qty = int(self.cash * ticket["target"] / price / 100) * 100 if buy else self.qty
        while qty:
            money = price * qty
            fee = (
                0
                if free
                else max(5.0, money * 0.00025)
                + money * 0.00001
                + (0 if buy else money * 0.0005)
            )
            if not buy or money + fee <= self.cash:
                break
            qty -= 100
        if not qty:
            return dict(**tx, blocked="资金不足一手")
        self.fees += fee
        impact = abs(price - op) * qty
        self.impact += impact
        self.turnover += money
        pnl = None
        if buy:
            self.spent = money + fee
            self.qty, self.since = qty, r["day"]
            self.cash -= self.spent
        else:
            self.cash += money - fee
            pnl = money - fee - self.spent
            self.qty, self.spent = 0, 0.0
        assert self.cash >= 0
        return dict(
            **tx, blocked=None, price=price, qty=qty, fee=fee, impact=impact, pnl=pnl
        )


def drawdown(xs):
    high, peak, bottom, worst, best_day = xs[0], 0, 0, 0.0, 0
    for i, v in enumerate(xs):
        if v > high:
            high, best_day = v, i
        if 1 - v / high > worst:
            worst, peak, bottom = 1 - v / high, best_day, i
    return worst, peak, bottom


def simulate(code, mode="full", cfg=None, start="", end="", free=False, detail=True):
    cfg = cfg or DEFAULT
    seq = [x for x in desk(code) if start <= x["row"]["day"] <= (end or "9999")]
    if len(seq) < 2:
        raise ValueError("所选区间至少需要两个交易日")
    a, b = Account(), Account()
    path, txs = [], []
    order = None
    for i, x in enumerate(seq):
        r = x["row"]
        tx = None
        if i:
            assert order is not None
            prev = seq[i - 1]["row"]
            tx = a.fill(code, prev, r, order, cfg["slip"], free)
            if tx:
                txs.append(tx)
            if not b.qty:
                b.fill(
                    code,
                    prev,
                    r,
                    dict(action="BUY", target=1.0, reason="期初买入"),
                    cfg["slip"],
                    free,
                )
        order = decide(x, mode, cfg, a)
        point = dict(
            day=r["day"],
            nav=a.value(r["close"]) / INITIAL,
            hold=b.value(r["close"]) / INITIAL,
            index=r["index"] / seq[0]["row"]["index"],
            weight=a.weight(r["close"]),
            qty=a.qty,
            cash=a.cash,
            order=order,
            tx=tx,
        )
        if detail:
            point["evidence"] = dict(
                row=r,
                news=x["news"],
                memory=x["memory"] if mode == "full" else [],
                weights=x["weights"] if mode == "full" else [1] * 24,
                votes=x["votes"],
                labelEnd=x["labelEnd"],
            )
        path.append(point)
    closed = [t["pnl"] for t in txs if t.get("pnl") is not None]
    metrics = dict(
        closed=len(closed),
        wins=sum(v > 0 for v in closed),
        fees=a.fees,
        impact=a.impact,
        turnover=a.turnover / INITIAL,
        exposure=sum(p["weight"] for p in path) / len(path),
        blocked=sum(bool(t["blocked"]) for t in txs),
        veto=sum(p["order"]["key"] == "veto" for p in path),
    )
    for key in ["nav", "hold", "index"]:
        dd, peak, bottom = drawdown([p[key] for p in path])
        metrics[key] = dict(
            ret=path[-1][key] - 1,
            dd=dd,
            peak=path[peak]["day"],
            bottom=path[bottom]["day"],
        )
    return dict(path=path, metrics=metrics, code=code, config=cfg, mode=mode, rule=RULE)


@router.get("")
def universe():
    data = snapshot()["stocks"]
    return dict(
        stocks={k: s["name"] for k, s in data.items()},
        days=[r["day"] for r in next(iter(data.values()))["rows"]],
        defaults=DEFAULT,
    )


@router.get("/{code}")
def run(
    code: str,
    mode: Literal["full", "review", "swarm", "kit"] = "full",
    start: str = "",
    end: str = "",
    threshold: float = Query(0.25, ge=0.05, le=0.8),
    cap: float = Query(0.6, ge=0.1, le=1.0),
    profit: float = Query(0.08, ge=0.01, le=0.5),
    loss: float = Query(0.04, ge=0.01, le=0.3),
    slip: int = Query(10, ge=0, le=50),
):
    if code not in snapshot()["stocks"]:
        raise HTTPException(404, "不在回测股票池")
    days = universe()["days"]
    if (
        (start and start not in days)
        or (end and end not in days)
        or (start or days[0]) >= (end or days[-1])
    ):
        raise HTTPException(422, "请选择至少两个连续交易日")
    return simulate(
        code,
        mode,
        dict(threshold=threshold, cap=cap, profit=profit, loss=loss, slip=slip),
        start,
        end,
    )
