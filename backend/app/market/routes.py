"""Versioned live endpoint, isolated from legacy simulated payloads."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from threading import Lock
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Query

from .features import daily_features
from .tencent import BEIJING, TencentAdapter, symbol_for

router = APIRouter(prefix="/api/v1/market", tags=["market"])
adapter = TencentAdapter()
DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "market.sqlite3"
locks = [Lock() for _ in range(64)]
logger = logging.getLogger(__name__)


def snapshot(symbol: str, period: str) -> tuple[dict, str]:
    path = Path(os.environ.get("STOCKINSIGHT_MARKET_DB", DEFAULT_DB))
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize concurrent requests for the same instrument without holding a
    # database transaction during an upstream call.
    with locks[hash((symbol, period)) % len(locks)], closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS snapshots(
                    symbol TEXT, period TEXT, payload TEXT, PRIMARY KEY(symbol, period))""")
        row = db.execute("SELECT payload FROM snapshots WHERE symbol=? AND period=?",
                         (symbol, period)).fetchone()
        cached = json.loads(row[0]) if row else None
        if cached:
            age = datetime.now(BEIJING) - datetime.fromisoformat(cached["fetched_at"])
            if 0 <= age.total_seconds() < 60:
                return cached, "cached"
        try:
            fresh = adapter.fetch(symbol, period)
            if cached and fresh["bars"][-1]["time"] < cached["bars"][-1]["time"]:
                raise ValueError("upstream regressed")
        except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError) as exc:
            logger.warning("Market %s %s unavailable: %s", symbol, period, type(exc).__name__)
            if cached:
                return cached, "stale"
            raise HTTPException(502, "暂无该标的行情，请核对代码或稍后重试。") from exc
        with db:
            db.execute("INSERT OR REPLACE INTO snapshots VALUES (?,?,?)",
                       (symbol, period, json.dumps(fresh, allow_nan=False)))
        return fresh, "live"


@router.get("/{code}")
def market(code: str, period: Literal["day", "minute"] = "day",
           limit: int = Query(300, ge=1, le=600)) -> dict:
    """沪深 A 股或沪深 300。日线不复权，分时为最近交易日的分钟价和增量成交手数。"""
    try:
        symbol = symbol_for(code)
    except ValueError as exc:
        raise HTTPException(422, "请输入沪深 A 股的 6 位代码或沪深 300 代码 000300。") from exc
    data, status = snapshot(symbol, period)
    bars = data["bars"]
    if period == "day":
        bars = daily_features(bars)
    return {**data, "bars": bars[-limit:], "status": status, "is_mock": False,
            "data_source": "腾讯财经", "volume_unit": "手", "adjustment": "none",
            "timezone": "Asia/Shanghai"}
