"""StockInsight FastAPI application.

Run locally from the backend directory:
    uvicorn app.main:app --reload --port 8000
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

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

APP_VERSION = "1.0.0"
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
        "A-share quote demo API. **All quotes are simulated mock data** for a "
        "course project; they are not real market data."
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
        "data_mode": "mock",
        "disclaimer": MOCK_DISCLAIMER,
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
        data_mode="mock",
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )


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


# Must be added last: the mount catches every non-API path, including "/".
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
