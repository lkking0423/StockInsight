"""Normalize Tencent's daily bars and cumulative intraday snapshots."""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone

import httpx

BEIJING = timezone(timedelta(hours=8))
BASE = "https://web.ifzq.gtimg.cn/appstock/app/"


def symbol_for(code: str) -> str:
    if code == "000300":  # CSI 300 index, not a Shenzhen stock
        return "sh000300"
    if re.fullmatch(r"(?:60[0135]|68[89])[0-9]{3}", code):
        return "sh" + code
    if re.fullmatch(r"(?:00[0123]|30[01])[0-9]{3}", code):
        return "sz" + code
    raise ValueError("unsupported code")


def number(raw, *, positive=False):
    value = float(raw)
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError("invalid value")
    return value


def daily(rows, now):
    bars = []
    for row in rows:
        day = date.fromisoformat(row[0])
        if day > now.date() or (bars and row[0] <= bars[-1]["time"]):
            raise ValueError("invalid daily order")
        opening, close, high, low = (number(v, positive=True) for v in row[1:5])
        if not low <= min(opening, close) <= max(opening, close) <= high:
            raise ValueError("inconsistent OHLC")
        bars.append(dict(time=day.isoformat(), open=opening, high=high, low=low,
                         close=close, volume=number(row[5]),
                         complete=day < now.date() or now.hour >= 15))
    return bars


def minutes(data, now):
    day = datetime.strptime(data["date"], "%Y%m%d").date()
    bars = []
    prior_volume = 0
    for row in data["data"]:
        clock, price, total, *_ = row.split()
        if not ("0930" <= clock <= "1130" or "1300" <= clock <= "1500"):
            continue
        stamp = datetime.combine(day, datetime.strptime(clock, "%H%M").time(), BEIJING)
        at = stamp.isoformat(timespec="minutes")
        volume = number(total)
        if volume < prior_volume or (bars and at <= bars[-1]["time"]):
            raise ValueError("invalid minute order or volume")
        if stamp > now:
            continue
        bars.append(dict(time=at, close=number(price, positive=True),
                         volume=volume - prior_volume, complete=stamp + timedelta(minutes=1) <= now))
        prior_volume = volume
    return bars


class TencentAdapter:
    def fetch(self, symbol: str, period: str) -> dict:
        if period == "day":
            path, params = "fqkline/get", {"param": f"{symbol},day,,,600,"}
        else:
            path, params = "minute/query", {"code": symbol}
        response = httpx.get(BASE + path, params=params, timeout=6, trust_env=False)
        response.raise_for_status()
        payload = response.json()
        now = datetime.now(BEIJING)
        block = payload["data"][symbol]
        quote = block["qt"][symbol]
        if quote[2] != symbol[2:] or not quote[1]:
            raise ValueError("unexpected security")
        bars = daily(block["day"], now) if period == "day" else minutes(block["data"], now)
        if not bars:
            raise ValueError("no bars")
        quote_day = str(quote[30])[:8]
        aligned = quote_day == bars[-1]["time"][:10].replace("-", "")
        previous = number(quote[4]) if aligned and quote[4] else None
        if not previous and period == "day" and len(bars) > 1:
            previous = bars[-2]["close"]
        return dict(code=symbol[2:], exchange=symbol[:2].upper(), name=quote[1],
                    prev_close=previous, bars=bars, period=period,
                    fetched_at=now.isoformat(timespec="seconds"))
