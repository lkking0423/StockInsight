"""Small market-data adapter seam for the v1 API contract.

The current implementation is the deterministic Mock adapter.  A future
AkShare/Tushare adapter can implement the same methods without changing the
HTTP layer or the frontend.
"""

from __future__ import annotations

from typing import Any

from .mock_data import STOCK_DATA, get_stock_payload, normalize_code

RANGE_POINTS = {"1M": 30, "3M": 90, "1Y": 90}


class MarketDataAdapter:
    data_source = "SIMULATED_DEMO_DATA"

    def search(self, query: str, limit: int = 10) -> list[dict[str, str]]:
        raise NotImplementedError

    def quote(self, code: str) -> dict[str, Any] | None:
        raise NotImplementedError

    def history(self, code: str, range_name: str = "3M") -> dict[str, Any] | None:
        raise NotImplementedError


class MockMarketAdapter(MarketDataAdapter):
    def search(self, query: str, limit: int = 10) -> list[dict[str, str]]:
        needle = query.strip().lower()
        if not needle:
            return []
        matches: list[dict[str, str]] = []
        for code, raw in STOCK_DATA.items():
            haystack = f"{code} {raw['name']} {raw['exchange']}".lower()
            if needle in haystack:
                matches.append(
                    {
                        "code": code,
                        "name": raw["name"],
                        "exchange": raw["exchange"],
                    }
                )
            if len(matches) >= limit:
                break
        return matches

    def quote(self, code: str) -> dict[str, Any] | None:
        normalized = normalize_code(code)
        if normalized is None or normalized not in STOCK_DATA:
            return None
        return get_stock_payload(normalized)

    def history(self, code: str, range_name: str = "3M") -> dict[str, Any] | None:
        normalized = normalize_code(code)
        if normalized is None or normalized not in STOCK_DATA:
            return None
        payload = get_stock_payload(normalized)
        points = payload["history"][-RANGE_POINTS.get(range_name, 90) :]
        return {
            "code": normalized,
            "range": range_name,
            "count": len(points),
            "points": points,
            "is_mock": True,
            "data_source": self.data_source,
            "disclaimer": payload["disclaimer"],
        }


market_adapter = MockMarketAdapter()
