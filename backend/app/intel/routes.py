"""Search, ingest, and serve public news for a code or keyword."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from .cleaner import clean_item
from .eastmoney import DEFAULT_DATA_DIR, EastmoneyNewsAdapter, normalize_query, search_keyword
from .store import IntelStore

router = APIRouter(prefix="/api/v1", tags=["intel"])
logger = logging.getLogger(__name__)
RESULT_LIMIT = 15


class IntelArticle(BaseModel):
    id: int
    source: str
    source_id: str
    media_name: str
    url: str
    published_at: str | None
    fetched_at: str
    raw_title: str
    raw_content: str
    clean_title: str
    clean_content: str


class IntelSearch(BaseModel):
    query: str
    search_keyword: str
    status: Literal["live", "cached"]
    count: int
    fetched_count: int | None
    discarded_count: int | None
    duplicate_count: int | None
    inserted_count: int
    searched_at: str | None
    items: list[IntelArticle]


@router.get("/intel", response_model=IntelSearch)
def search_intel(
    q: str = Query(..., min_length=1, max_length=64, description="A 股代码或新闻关键词"),
) -> dict:
    query = normalize_query(q)
    if not query:
        raise HTTPException(status_code=422, detail="请输入股票代码或新闻关键词。")

    keyword = search_keyword(query)
    cache_key = keyword.casefold()
    db_path = os.getenv("STOCKINSIGHT_INTEL_DB")
    store = IntelStore(Path(db_path) if db_path else DEFAULT_DATA_DIR / "intel.sqlite3")
    adapter = EastmoneyNewsAdapter(timeout=6.0)

    try:
        raw_items = adapter.fetch(query, limit=RESULT_LIMIT, preserve_markup=True)
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Eastmoney search failed: %s", type(exc).__name__)
        items = store.cached_results(cache_key, RESULT_LIMIT)
        if not items:
            raise HTTPException(
                status_code=502,
                detail="东方财富资讯暂时不可用，且该关键词暂无已入库记录，请稍后重试。",
            ) from exc
        status = "cached"
        fetched_count = None
        discarded_count = None
        duplicate_count = None
        inserted_count = 0
        searched_at = None
    else:
        searched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        cleaned = [item for raw in raw_items if (item := clean_item(raw)) is not None]
        items, inserted_count = store.save_results(cache_key, cleaned, searched_at)
        status = "live"
        fetched_count = len(raw_items)
        discarded_count = fetched_count - len(cleaned)
        duplicate_count = len(cleaned) - len(items)

    return {
        "query": query,
        "search_keyword": keyword,
        "status": status,
        "count": len(items),
        "fetched_count": fetched_count,
        "discarded_count": discarded_count,
        "duplicate_count": duplicate_count,
        "inserted_count": inserted_count,
        "searched_at": searched_at,
        "items": items,
    }
