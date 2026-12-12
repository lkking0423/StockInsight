import json
import sqlite3
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.market import routes
from app.market.features import daily_features
from app.market.tencent import BEIJING, daily, minutes, symbol_for

client = TestClient(app)
now = datetime(2026, 12, 11, 14, 0, tzinfo=BEIJING)


def test_symbols():
    assert symbol_for("600519") == "sh600519"
    assert symbol_for("002594") == "sz002594"
    assert symbol_for("000300") == "sh000300"
    for bad in ["999999", "60051", "123456", "sz002594", "6005ab"]:
        assert client.get("/api/v1/market/" + bad).status_code == 422


def test_normalize_and_check_ohlc():
    bars = daily([["2026-12-10", "9", "10", "11", "8", "500"],
                  ["2026-12-11", "10", "11", "12", "9", "700"]], now)
    assert bars[0]["close"] == 10 and bars[0]["complete"]
    assert bars[1]["volume"] == 700 and not bars[1]["complete"]
    with pytest.raises(ValueError):
        daily([["2026-12-11", 10, 9, 8, 7, 100]], now)
    with pytest.raises(ValueError):
        daily([["2026-12-11", 10, 9, 11, 7, "NaN"]], now)


def test_minutes_exclude_lunch_afterhours_and_future():
    rows = ["0930 10 120", "0931 10 130", "1130 11 140", "1200 11 140",
            "1300 11 140", "1400 10 150", "1500 11 180", "1530 11 200"]
    data = {"date": "20261211", "data": rows}
    bars = minutes(data, now)
    assert [b["volume"] for b in bars] == [120, 10, 10, 0, 10]
    assert bars[-1]["time"] == "2026-12-11T14:00+08:00"
    assert not bars[-1]["complete"]
    assert sum(b["volume"] for b in minutes(data, now.replace(hour=17))) == 180
    with pytest.raises(ValueError):
        minutes({"date": "20261211", "data": ["0930 10 20", "0931 11 10"]}, now)


def test_indicators_warmup_and_no_future_leakage():
    bars = [{"close": i, "volume": 80} for i in range(1, 21)]
    before = daily_features(bars)
    result = daily_features(bars + [{"close": 21, "volume": 160}])
    assert before == result[:-1]
    assert result[3]["ma5"] is None and result[4]["ma5"] == 3
    assert result[-1]["ma20"] == 11.5 and result[-1]["ma10"] == 16.5
    assert result[13]["rsi14"] is None and result[14]["rsi14"] == 100
    assert result[-1]["unusual"] and result[-1]["volume_ratio"] == 2
    assert result[1]["dif"] == pytest.approx(2/13 - 2/27, abs=1e-5)
    assert result[1]["macd"] == pytest.approx(1.6 * (2/13 - 2/27), abs=1e-5)
    assert result[-1]["volatility20"] > 0


def test_market_cache_and_stale_fallback(tmp_path, monkeypatch):
    path = tmp_path / "quotes.db"
    monkeypatch.setenv("STOCKINSIGHT_MARKET_DB", str(path))
    def fetch(symbol, period):
        return dict(code=symbol[2:], period=period, fetched_at=datetime.now(BEIJING).isoformat(),
                    bars=[dict(time=f"2026-01-{i:02d}", close=i, volume=100) for i in range(1, 25)])
    monkeypatch.setattr(routes.adapter, "fetch", fetch)
    url = "/api/v1/market/002594"
    result = client.get(url + "?limit=1").json()
    assert not result["is_mock"] and result["status"] == "live"
    assert len(result["bars"]) == 1 and result["bars"][0]["ma20"] == 14.5

    def offline(*args):
        raise httpx.ReadTimeout("offline")
    monkeypatch.setattr(routes.adapter, "fetch", offline)
    assert client.get(url).json()["status"] == "cached"
    with sqlite3.connect(path) as db:
        payload = json.loads(db.execute("select payload from snapshots").fetchone()[0])
        payload["fetched_at"] = "2001-01-01T00:00:00+08:00"
        db.execute("update snapshots set payload=?", (json.dumps(payload),))
    stale = client.get(url).json()
    assert stale["status"] == "stale" and stale["fetched_at"] == payload["fetched_at"]
    assert client.get(url + "?period=minute").status_code == 502
    assert client.get(url + "?limit=601").status_code == 422
