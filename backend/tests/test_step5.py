import math
from copy import deepcopy

import pytest
from app.backtest import DEFAULT, Account, drawdown, simulate, universe
from app.main import app
from app.strategy import decide, desk, feedback, retrieve, snapshot
from fastapi.testclient import TestClient


def candle(day, op=10):
    return {"day": "2026-09-" + str(day), "open": op, "close": 10}


buy = dict(action="BUY", target=0.6, reason="test")
sell = dict(action="SELL", target=0, reason="test")


def test_limits_t1_and_expenses():
    a = Account()

    def execute(side, date, op, code="002594"):
        return a.fill(code, candle(date - 1), candle(date, op), side, 10)

    assert execute(sell, 11, 10)["blocked"] == "无可卖持仓"
    assert execute(buy, 12, 11)["blocked"] == "开盘涨停"
    assert execute(buy, 12, 12, "300014")["blocked"] == "开盘涨停"
    assert a.cash == 1000000
    b = execute(buy, 13, 10)
    assert a.qty % 100 == 0 and b["price"] == pytest.approx(10.01)
    assert b["fee"] == pytest.approx(a.qty * b["price"] * 0.00026)
    assert execute(sell, 13, 10)["blocked"] == "T+1 锁定"
    assert execute(sell, 14, 9)["blocked"] == "开盘跌停"
    assert execute(sell, 14, 8, "300014")["blocked"] == "开盘跌停"
    ex = execute(sell, 15, 10)
    assert ex["price"] == pytest.approx(9.99)
    assert ex["fee"] == pytest.approx(ex["qty"] * ex["price"] * 0.00076)
    assert ex["pnl"] == pytest.approx(-a.fees - a.impact)
    assert a.cash == pytest.approx(1000000 + ex["pnl"])
    assert Account(cash=1100).fill(
        "002594", candle(13), candle(14), dict(buy, target=1), 0
    )["fee"] == pytest.approx(5.01)


def test_no_time_travel():
    rows = desk("002594")
    x = rows[32]
    r = x["row"]
    docs = [
        dict(id=str(i), dir=1, source="news", time=r["day"] + h)
        for i, h in enumerate((" 14:59:59", " 15:00:00", " 15:00:01"))
    ]
    assert {n["id"] for n in retrieve(r, docs, [], [])[0]} == {"0", "1"}
    bars = [e["row"].copy() for e in rows]
    votes = [e["votes"] for e in rows]
    before = feedback(bars, votes, 32)
    for b in bars[32:]:
        b["close"] *= 10
    assert feedback(bars, votes, 32) == before
    shocked = deepcopy(x)
    shocked["memory"] = [dict(day=bars[j]["day"], ret=-0.05) for j in range(3)]
    shocked["stats"]["mu"] = 0.7
    assert decide(shocked, "full", DEFAULT, Account())["key"] == "veto"


def test_calendar_position_and_evidence():
    days = universe()["days"]
    for code in snapshot()["stocks"]:
        path = simulate(code)["path"]
        assert [p["day"] for p in path] == days
        prev = None
        for p in path:
            ev = p["evidence"]
            assert len(ev["votes"]) == 24 and all(
                0.6 <= w <= 1.4 for w in ev["weights"]
            )
            assert not set(ev["row"]).intersection(
                ["label", "target", "ret", "future5", "y"]
            )
            assert ev["labelEnd"] < p["day"]
            assert all(t["time"] <= p["day"] + " 15:00:00" for t in ev["news"])
            assert all(t["mature"][:7] < p["day"][:7] for t in ev["memory"])
            assert math.isclose(
                p["cash"] + p["qty"] * ev["row"]["close"], p["nav"] * 1e6
            )
            assert math.isclose(sum(p["order"][k] for k in ["buy", "hold", "sell"]), 1)
            if prev:
                assert (p["tx"] is not None) == (prev["order"]["action"] != "HOLD")
                if p["tx"]:
                    assert (
                        p["tx"]["signal"] == prev["day"]
                        and p["tx"]["open"] == ev["row"]["open"]
                    )
            else:
                assert p["tx"] is None and p["index"] == p["hold"] == p["nav"] == 1
            prev = p
    assert drawdown([1, 2, 1, 1.5]) == (0.5, 1, 2)


def test_endpoints_and_replay():
    c = TestClient(app)
    uri = "/api/v1/backtest/002594"
    assert c.get(uri + "?threshold=0").status_code == 422
    assert c.get(uri + "?start=2026-09-25").status_code == 422
    assert c.get(uri.replace("002594", "123456")).status_code == 404
    r = c.get(uri + "?start=2026-09-24&end=2026-09-28").json()
    assert len(r["path"]) == 2 and r["path"][1]["tx"]["side"] == "BUY"
    assert r["metrics"]["closed"] == 0
    assert simulate("002594")["metrics"]["nav"]["ret"] == pytest.approx(-0.039343548)


def test_replay_prefix_matches_even_when_future_changes(monkeypatch):
    import app.strategy as strategy

    raw = deepcopy(snapshot())
    code = "002594"
    before = simulate(code)["path"][:64]
    stock = raw["stocks"][code]
    for r in stock["rows"][64:]:
        r["score"] = 1.0
        r["close"] *= 1.2
        r["open"] *= 0.7
        r["sent"] = -1
    cutoff = stock["rows"][63]["day"] + " 15:00:00"
    stock["docs"] = [d for d in stock["docs"] if d["time"] <= cutoff]
    monkeypatch.setattr(strategy, "snapshot", lambda: raw)
    desk.cache_clear()
    try:
        assert before == simulate(code)["path"][:64]
    finally:
        desk.cache_clear()


def test_orders_and_holiday_accounting():
    path = simulate("002594")["path"]
    bydate = {p["day"]: p for p in path}
    entry = bydate["2026-09-24"]["order"]
    assert entry["action"] == "BUY" and abs(entry["target"] - 0.41258439) < 1e-7
    assert bydate["2026-09-28"]["qty"] == 4800
    assert bydate["2026-10-22"]["order"]["key"] == "loss"
    assert bydate["2026-10-23"]["tx"]["pnl"] == pytest.approx(-20905.10, abs=0.01)
    assert bydate["2026-10-29"]["order"]["risks"][0].startswith("R4")
    assert bydate["2026-10-30"]["order"]["risks"][0].startswith("R1")
    x = simulate("002594", cfg={**DEFAULT, "cap": 0.10})["path"]
    assert all(p["order"]["target"] <= 0.10 for p in x if p["order"]["action"] == "BUY")
    for p in path:
        assert p["order"]["evidenceIds"] == [d["id"] for d in p["evidence"]["news"]]
        assert all("collectedUtc" in d for d in p["evidence"]["news"])


def test_pdf_delivery():
    c = TestClient(app)
    for name in ("StockInsight_Report_5.pdf", "Review_5.pdf"):
        response = c.get("/" + name)
        assert (
            response.status_code == 200
            and response.headers["content-type"] == "application/pdf"
        )
        assert response.content.startswith(b"%PDF")
