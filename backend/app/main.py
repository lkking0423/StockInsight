"""StockInsight FastAPI application.

Run locally from the backend directory:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, RedirectResponse

from .backtest import router as backtest_router
from .fusion import router as fusion_router
from .intel.routes import router as intel_router
from .market.routes import router as market_router
from .market_adapter import market_adapter

from .mock_data import (
    DATA_SOURCE,
    MOCK_DISCLAIMER,
    STOCK_DATA,
    get_stock_payload,
    normalize_code,
    supported_codes,
)
from .models import ErrorDetail, HealthResponse, StockResponse

load_dotenv()

APP_VERSION = "5.0.0"
DEFAULT_ORIGINS = (
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:4173,http://127.0.0.1:4173"
)
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _cors_origins() -> list[str]:
    raw = os.getenv("ALLOWED_ORIGINS", DEFAULT_ORIGINS)
    origins = [item.strip().rstrip("/") for item in raw.split(",") if item.strip()]
    return origins or [origin.strip() for origin in DEFAULT_ORIGINS.split(",")]


app = FastAPI(
    title="StockInsight API",
    description=(
        "Real A-share OHLCV and intraday prices under /api/v1/market, legacy mock routes and news "
        "from Eastmoney's public search. Frozen research under /api/v1/fusion and /api/v1/backtest."
    ),
    version=APP_VERSION,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_origin_regex=os.getenv("ALLOWED_ORIGIN_REGEX") or None,
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


def api_root() -> dict[str, object]:
    return {
        "service": "StockInsight API",
        "version": APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
        "data_mode": "mixed",
        "market": "/api/v1/market/002594",
    }


# On a single-port deployment (for example the course server), the built
# frontend is mounted at "/" and the API remains under "/api".  Without a
# build (local development / Render API-only), "/" keeps the JSON service info.
if not STATIC_DIR.is_dir():
    app.add_api_route("/", api_root, include_in_schema=False)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="stockinsight-api",
        version=APP_VERSION,
        data_mode="mixed",
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


# ---------------------------------------------------------------------------
# v1 contract recommended by the course guidance. The original /api/stock
# route is kept so the already-deployed frontend continues to work unchanged.
# ---------------------------------------------------------------------------
@app.get("/api/v1/health", response_model=HealthResponse, tags=["v1"])
def health_v1() -> HealthResponse:
    return health()


@app.get("/api/v1/stocks/search", tags=["v1"])
def search_stocks(
    q: str = Query(..., min_length=1, max_length=32, description="代码、中文名或交易所"),
) -> dict[str, object]:
    items = market_adapter.search(q)
    return {
        "query": q,
        "count": len(items),
        "items": items,
        "is_mock": True,
        "data_source": DATA_SOURCE,
    }


@app.get("/api/v1/stocks/{code}/quote", response_model=StockResponse, tags=["v1"])
def stock_quote_v1(code: str) -> dict[str, object]:
    payload = market_adapter.quote(code)
    if payload is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "stock_not_found",
                "message": f"未找到股票代码“{code.strip()[:16]}”。",
                "code": code.strip()[:16],
                "suggestions": ["600519", "300750", "000001"],
            },
        )
    return payload


@app.get("/api/v1/stocks/{code}/history", tags=["v1"])
def stock_history_v1(
    code: str,
    range: str = Query("3M", pattern="^(1M|3M|1Y)$", description="1M, 3M or 1Y"),
) -> dict[str, object]:
    payload = market_adapter.history(code, range)
    if payload is None:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "stock_not_found",
                "message": f"未找到股票代码“{code.strip()[:16]}”。",
                "code": code.strip()[:16],
                "suggestions": ["600519", "300750", "000001"],
            },
        )
    return payload


@app.get(
    "/api/stock/{code}",
    response_model=StockResponse,
    tags=["stock"],
    responses={
        404: {
            "model": ErrorDetail,
            "description": "The stock code is malformed or is not in the mock universe.",
        }
    },
)
def stock(code: str) -> dict[str, object]:
    normalized = normalize_code(code)
    if normalized is None or normalized not in STOCK_DATA:
        shown = code.strip().upper()[:16] if code.strip() else "（空代码）"
        raise HTTPException(
            status_code=404,
            detail={
                "error": "stock_not_found",
                "message": (
                    f"未找到股票代码“{shown}”。本演示仅收录 10 只 A 股，"
                    "请尝试 600519、300750 或 000001。"
                ),
                "code": shown,
                "suggestions": ["600519", "300750", "000001"],
            },
        )

    payload = get_stock_payload(normalized)
    # Keep this assertion close to the transport boundary: the UI relies on
    # this explicit marker to render its "模拟数据" badge.
    assert payload["data_source"] == DATA_SOURCE
    return payload


@app.get("/api/stocks", tags=["stock"])
def stocks() -> dict[str, object]:
    """List the demo universe so the UI never advertises unsupported codes."""
    return {
        "items": supported_codes(),
        "count": len(supported_codes()),
        "is_mock": True,
        "disclaimer": MOCK_DISCLAIMER,
    }


app.include_router(market_router)
app.include_router(intel_router)
app.include_router(fusion_router)
app.include_router(backtest_router)


def _course_pdf(name):
    for path in (STATIC_DIR.parent.parent / "docs" / name, STATIC_DIR / name):
        if path.is_file():
            return FileResponse(path)
    return RedirectResponse("https://github.com/lkking0423/StockInsight/blob/main/docs/" + name)


@app.get("/StockInsight_Report_5.pdf", include_in_schema=False)
def study_paper():
    return _course_pdf("StockInsight_Report_5.pdf")


@app.get("/Review_5.pdf", include_in_schema=False)
def study_review():
    return _course_pdf("Review_5.pdf")


# Must be added last: the mount catches every non-API path, including "/".
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
