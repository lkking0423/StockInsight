#!/usr/bin/env python3
"""CP1 command-line entry point.

Usage (from backend/):
    python adapter.py 600519
    python adapter.py 600519 --limit 15

The command prints real Eastmoney news records and saves a raw JSON snapshot.
"""

from __future__ import annotations

import argparse
import sys

from app.intel.eastmoney import EastmoneyNewsAdapter, normalize_query
from app.mock_data import STOCK_DATA


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch real A-share off-market news (CP1).")
    parser.add_argument("query", help="stock code or keyword, e.g. 600519")
    parser.add_argument("--limit", type=int, default=15, help="number of records (default: 15)")
    args = parser.parse_args()

    if args.limit < 10:
        parser.error("--limit must be at least 10 for CP1")

    adapter = EastmoneyNewsAdapter()
    try:
        items = adapter.fetch(args.query, limit=args.limit)
    except Exception as exc:
        print(f"FETCH_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    if len(items) < 10:
        print(f"CP1_FAIL: only {len(items)} records fetched", file=sys.stderr)
        return 1

    print("=" * 78)
    print("CP1 · 场外信息源抓取")
    print(f"源站: 东方财富新闻搜索 ({adapter.source})")
    normalized = normalize_query(args.query)
    keyword = STOCK_DATA.get(normalized, {}).get("name", normalized)
    print(f"查询: {args.query} -> {normalized}（搜索词：{keyword}）")
    print(f"条数: {len(items)}（CP1 要求 >= 10）")
    print("=" * 78)

    for index, item in enumerate(items, 1):
        print(f"\n[{index:02d}] {item.title}")
        print(f"     发布时间: {item.published_at}")
        print(f"     来源: {item.source} / media_id={item.source_id}")
        print(f"     原文链接: {item.url}")
        print(f"     原始正文: {item.raw_content}")

    saved = adapter.save_raw(args.query, items)
    print("\n" + "-" * 78)
    print(f"RAW_SAVED: {saved}")
    print(f"RAW_JSONP_SAVED: {saved.with_suffix('.jsonp')}")
    print(f"CP1_PASS: {len(items)} real records")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
