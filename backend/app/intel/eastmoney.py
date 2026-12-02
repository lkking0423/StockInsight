"""Eastmoney news search adapter.

CP1 only: this module fetches real, public news search results and keeps the
raw title/content/url/time. Cleaning, deduplication and persistence are CP2.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from ..mock_data import STOCK_DATA

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = BACKEND_ROOT / "data"
ENDPOINT = "https://search-api-web.eastmoney.com/search/jsonp"
CODE_RE = re.compile(r"^(?:(?:SH|SZ|BJ))?(\d{6})(?:\.(?:SH|SZ|BJ))?$", re.I)


@dataclass
class RawIntelItem:
    stock_code: str
    source: str
    title: str
    raw_content: str
    url: str
    published_at: str
    source_id: str = ""


def normalize_query(raw: str) -> str:
    """Keep a six-digit code, otherwise use the keyword as-is."""
    value = (raw or "").strip()
    match = CODE_RE.fullmatch(value)
    return match.group(1) if match else value


def _jsonp_payload(text: str) -> dict[str, Any]:
    body = text.strip()
    if body.startswith("callback(") and body.endswith(")"):
        body = body[len("callback(") : -1]
    return json.loads(body)


class EastmoneyNewsAdapter:
    source = "eastmoney_news"
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/125.0.0.0 Safari/537.36"
        ),
        "Referer": "https://so.eastmoney.com/",
    }

    def __init__(self, timeout: float = 20.0) -> None:
        self.timeout = timeout
        self.last_raw_jsonp = ""

    @staticmethod
    def _clean_text(value: str) -> str:
        # CP1 preserves raw text but strips search-highlight markup.
        text = re.sub(r"<[^>]+>", "", html.unescape(value or ""))
        return text.replace("\xa0", " ").strip()

    def fetch(self, query: str, limit: int = 15) -> list[RawIntelItem]:
        normalized = normalize_query(query)
        if not normalized:
            raise ValueError("query must not be empty")

        # Searching the Chinese name gives more stock-specific headlines than
        # searching a bare six-digit code. Unknown symbols still use the code.
        keyword = STOCK_DATA.get(normalized, {}).get("name", normalized)

        param = {
            "uid": "",
            "keyword": keyword,
            "type": ["cmsArticleWebOld"],
            "client": "web",
            "clientType": "web",
            "clientVersion": "curr",
            "param": {
                "cmsArticleWebOld": {
                    "searchScope": "default",
                    "sort": "time",
                    "pageIndex": 1,
                    "pageSize": max(limit, 20),
                    "preTag": "",
                    "postTag": "",
                }
            },
        }
        response = httpx.get(
            ENDPOINT,
            params={
                "cb": "callback",
                "param": json.dumps(param, ensure_ascii=False, separators=(",", ":")),
            },
            headers=self.headers,
            timeout=self.timeout,
            follow_redirects=True,
        )
        response.raise_for_status()
        self.last_raw_jsonp = response.text
        payload = _jsonp_payload(response.text)
        rows = payload.get("result", {}).get("cmsArticleWebOld") or []

        items: list[RawIntelItem] = []
        seen: set[str] = set()
        for row in rows:
            title = self._clean_text(str(row.get("title", "")))
            raw_content = self._clean_text(str(row.get("content", "")))
            url = str(row.get("url", "")).strip()
            published_at = str(row.get("date", "")).strip()
            if not title or not raw_content or not url:
                continue
            dedupe_key = f"{title}|{url}|{published_at[:10]}"
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            items.append(
                RawIntelItem(
                    stock_code=normalized,
                    source=self.source,
                    title=title,
                    raw_content=raw_content,
                    url=url,
                    published_at=published_at,
                    source_id=str(row.get("code", "")),
                )
            )
            if len(items) >= limit:
                break
        return items

    def save_raw(self, query: str, items: list[RawIntelItem]) -> Path:
        """Save the parsed raw records as an auditable CP1 snapshot."""
        DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        normalized = normalize_query(query)
        safe_name = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff_-]+", "_", normalized) or "query"
        path = DEFAULT_DATA_DIR / f"sample_raw_{safe_name}.json"
        payload = {
            "source": self.source,
            "query": query,
            "normalized_query": normalized,
            "search_keyword": STOCK_DATA.get(normalized, {}).get("name", normalized),
            "endpoint": ENDPOINT,
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "count": len(items),
            "items": [asdict(item) for item in items],
        }
        raw_path = DEFAULT_DATA_DIR / f"sample_raw_{safe_name}.jsonp"
        raw_path.write_text(self.last_raw_jsonp, encoding="utf-8")
        payload["raw_jsonp_file"] = raw_path.name
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path
