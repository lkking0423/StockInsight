"""Pydantic response contracts shown in the generated OpenAPI docs."""

from typing import Literal

from pydantic import BaseModel, Field


class HistoryPoint(BaseModel):
    date: str = Field(description="Trading date in YYYY-MM-DD format")
    close: float = Field(description="Simulated closing price")


class StockResponse(BaseModel):
    code: str
    name: str
    exchange: Literal["SH", "SZ", "BJ"]
    price: float
    change_percent: float
    volume: int = Field(description="Simulated volume in shares")
    history: list[HistoryPoint]
    open: float
    high: float
    low: float
    prev_close: float
    turnover_rate: float
    market_cap: int
    is_mock: bool
    data_source: str
    disclaimer: str
    updated_at: str


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    version: str
    data_mode: Literal["mixed"]
    timestamp: str


class ErrorDetail(BaseModel):
    error: str
    message: str
    code: str
    suggestions: list[str] = Field(default_factory=list)
