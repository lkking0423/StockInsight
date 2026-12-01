"""Deterministic, explicitly-labelled mock market data.

IMPORTANT: every quote in this module is simulated for a course project.
No value here is a real market quote and must not be used for investing.
"""

from __future__ import annotations

import math
import random
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

DATA_SOURCE = "SIMULATED_DEMO_DATA"
MOCK_DISCLAIMER = (
    "本接口返回的全部行情均为教学演示用模拟数据，不代表任何真实证券的交易信息，"
    "不构成投资建议。"
)

# The numbers below were authored for the demo. They are not fetched from an
# exchange and are intentionally kept in source control so the demo is stable.
MOCK_STOCKS: dict[str, dict[str, Any]] = {
    "600519": {
        "name": "贵州茅台",
        "exchange": "SH",
        "price": 1588.00,
        "prev_close": 1562.50,
        "open": 1568.00,
        "high": 1596.80,
        "low": 1550.20,
        "volume": 2_845_600,
        "turnover_rate": 0.22,
        "market_cap": 1_995_000_000_000,
        "history_start": 1468.00,
        "seed": 519,
    },
    "000001": {
        "name": "平安银行",
        "exchange": "SZ",
        "price": 11.68,
        "prev_close": 11.52,
        "open": 11.50,
        "high": 11.75,
        "low": 11.45,
        "volume": 98_765_400,
        "turnover_rate": 0.51,
        "market_cap": 226_600_000_000,
        "history_start": 10.72,
        "seed": 1,
    },
    "300750": {
        "name": "宁德时代",
        "exchange": "SZ",
        "price": 268.40,
        "prev_close": 273.10,
        "open": 272.80,
        "high": 274.20,
        "low": 266.50,
        "volume": 32_450_000,
        "turnover_rate": 0.84,
        "market_cap": 1_181_000_000_000,
        "history_start": 241.30,
        "seed": 750,
    },
    "601318": {
        "name": "中国平安",
        "exchange": "SH",
        "price": 53.27,
        "prev_close": 52.83,
        "open": 52.90,
        "high": 53.66,
        "low": 52.55,
        "volume": 46_210_000,
        "turnover_rate": 0.43,
        "market_cap": 970_500_000_000,
        "history_start": 49.80,
        "seed": 318,
    },
    "000858": {
        "name": "五粮液",
        "exchange": "SZ",
        "price": 132.60,
        "prev_close": 133.20,
        "open": 133.10,
        "high": 134.05,
        "low": 131.90,
        "volume": 15_680_000,
        "turnover_rate": 0.40,
        "market_cap": 514_700_000_000,
        "history_start": 128.40,
        "seed": 858,
    },
    "600036": {
        "name": "招商银行",
        "exchange": "SH",
        "price": 41.28,
        "prev_close": 40.82,
        "open": 40.90,
        "high": 41.46,
        "low": 40.72,
        "volume": 58_330_000,
        "turnover_rate": 0.28,
        "market_cap": 1_041_000_000_000,
        "history_start": 37.95,
        "seed": 36,
    },
    "002594": {
        "name": "比亚迪",
        "exchange": "SZ",
        "price": 278.90,
        "prev_close": 272.60,
        "open": 273.50,
        "high": 281.20,
        "low": 271.80,
        "volume": 21_970_000,
        "turnover_rate": 1.89,
        "market_cap": 811_400_000_000,
        "history_start": 249.50,
        "seed": 2594,
    },
    "688981": {
        "name": "中芯国际",
        "exchange": "SH",
        "price": 94.56,
        "prev_close": 95.46,
        "open": 95.20,
        "high": 96.30,
        "low": 93.80,
        "volume": 37_820_000,
        "turnover_rate": 1.92,
        "market_cap": 754_900_000_000,
        "history_start": 88.20,
        "seed": 8981,
    },
    "601899": {
        "name": "紫金矿业",
        "exchange": "SH",
        "price": 18.42,
        "prev_close": 18.08,
        "open": 18.12,
        "high": 18.55,
        "low": 18.02,
        "volume": 124_600_000,
        "turnover_rate": 0.64,
        "market_cap": 486_200_000_000,
        "history_start": 16.35,
        "seed": 1899,
    },
    "000651": {
        "name": "格力电器",
        "exchange": "SZ",
        "price": 43.15,
        "prev_close": 43.15,
        "open": 43.08,
        "high": 43.52,
        "low": 42.86,
        "volume": 27_430_000,
        "turnover_rate": 0.49,
        "market_cap": 242_800_000_000,
        "history_start": 40.20,
        "seed": 651,
    },
}

_BUSINESS_DAYS = 90
_CODE_RE = re.compile(r"^(?:(?:SH|SZ|BJ))?(\d{6})(?:\.(?:SH|SZ|BJ))?$", re.IGNORECASE)


def normalize_code(raw_code: str) -> str | None:
    """Accept 600519, 600519.SH, sh600519; return the canonical six digits."""
    if not isinstance(raw_code, str):
        return None
    match = _CODE_RE.fullmatch(raw_code.strip())
    return match.group(1) if match else None


def _recent_business_days(count: int) -> list[date]:
    cursor = date.today()
    days: list[date] = []
    while len(days) < count:
        if cursor.weekday() < 5:
            days.append(cursor)
        cursor -= timedelta(days=1)
    return list(reversed(days))


def _build_history(start: float, end: float, seed: int) -> list[dict[str, Any]]:
    """Create a deterministic pseudo-random walk anchored to the mock price."""
    rng = random.Random(seed)
    days = _recent_business_days(_BUSINESS_DAYS)
    phase = rng.uniform(0, math.tau)
    points: list[dict[str, Any]] = []

    for index, day in enumerate(days):
        progress = index / (_BUSINESS_DAYS - 1)
        trend = start + (end - start) * progress
        envelope = 0.011 + 0.008 * math.sin(math.pi * progress)
        wave = math.sin(index / 5.5 + phase) * envelope
        wave += math.sin(index / 13.0 + phase / 2) * envelope * 0.55
        noise = rng.gauss(0, 0.0038)
        close = max(0.01, trend * (1 + wave + noise))
        points.append({"date": day.isoformat(), "close": round(close, 2)})

    # Make the series end exactly at the headline mock price.
    points[-1]["close"] = round(end, 2)
    return points


def _build_stock(code: str, raw: dict[str, Any]) -> dict[str, Any]:
    price = float(raw["price"])
    prev_close = float(raw["prev_close"])
    change_percent = round((price - prev_close) / prev_close * 100, 2)
    return {
        "code": code,
        "name": raw["name"],
        "exchange": raw["exchange"],
        "price": round(price, 2),
        "change_percent": change_percent,
        "volume": int(raw["volume"]),
        "history": _build_history(float(raw["history_start"]), price, int(raw["seed"])),
        "open": round(float(raw["open"]), 2),
        "high": round(float(raw["high"]), 2),
        "low": round(float(raw["low"]), 2),
        "prev_close": round(prev_close, 2),
        "turnover_rate": float(raw["turnover_rate"]),
        "market_cap": int(raw["market_cap"]),
    }


STOCK_DATA: dict[str, dict[str, Any]] = {
    code: _build_stock(code, raw) for code, raw in MOCK_STOCKS.items()
}


def get_stock_payload(code: str) -> dict[str, Any]:
    """Return a copy so callers cannot mutate the module-level mock store."""
    stock = dict(STOCK_DATA[code])
    stock["history"] = [dict(point) for point in STOCK_DATA[code]["history"]]
    stock["data_source"] = DATA_SOURCE
    stock["is_mock"] = True
    stock["disclaimer"] = MOCK_DISCLAIMER
    stock["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return stock


def supported_codes() -> list[dict[str, str]]:
    return [
        {"code": code, "name": raw["name"], "exchange": raw["exchange"]}
        for code, raw in MOCK_STOCKS.items()
    ]
