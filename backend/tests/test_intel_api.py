import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.intel.eastmoney import EastmoneyNewsAdapter, RawIntelItem
from app.main import app


def article(**overrides) -> RawIntelItem:
    return RawIntelItem(**({
        "stock_code": "600519",
        "source": "eastmoney_news",
        "source_id": "12345",
        "media_name": "测试媒体",
        "title": "<em>贵州茅台</em>公告",
        "raw_content": (
            "<p>公司&nbsp;披露<em>季度数据</em>。<script>异常脚本</script></p>"
            "<p>免责声明：仅供参考。</p><p>责任编辑：甲</p>"
        ),
        "url": "https://finance.eastmoney.com/a/12345.html",
        "published_at": "2026-12-06 12:07:52",
    } | overrides))


@pytest.fixture
def database(monkeypatch, tmp_path) -> Path:
    path = tmp_path / "intel.sqlite3"
    monkeypatch.setenv("STOCKINSIGHT_INTEL_DB", str(path))
    return path


def test_search_cleans_and_deduplicates_across_queries(monkeypatch, database) -> None:
    original = article()
    duplicates = [
        article(raw_content="另一条抓取片段。"),
        article(
            url="https://finance.eastmoney.com/a/98765.html",
            raw_content="<p>公司  披露季度数据。</p>",
        ),
    ]
    other = article(
        url="https://finance.eastmoney.com/a/54321.html",
        raw_content="公司的其他消息。<br>推荐阅读：行业动态",
        published_at="无效时间",
    )

    def fetch(self, query, limit, *, preserve_markup):
        assert preserve_markup
        assert limit == 15
        if query == "量子通信":
            return [original]
        assert query == "600519"
        return [original, *duplicates, other, article(title=""), article(url="javascript:alert(1)")]

    monkeypatch.setattr(EastmoneyNewsAdapter, "fetch", fetch)
    with TestClient(app) as client:
        first = client.get("/api/v1/intel", params={"q": "SH600519"})
        repeated = client.get("/api/v1/intel", params={"q": "600519.SH"})
        keyword = client.get("/api/v1/intel", params={"q": "量子通信"})
    assert first.status_code == repeated.status_code == keyword.status_code == 200
    data = first.json()
    assert data["search_keyword"] == "贵州茅台"
    assert data["status"] == "live"
    assert (data["fetched_count"], data["count"], data["inserted_count"]) == (6, 2, 2)
    assert (data["discarded_count"], data["duplicate_count"]) == (2, 2)
    assert data["searched_at"].endswith("+00:00")
    first_item, second_item = data["items"]
    assert first_item["raw_title"] == original.title
    assert first_item["raw_content"] == original.raw_content
    assert first_item["clean_title"] == "贵州茅台公告"
    assert first_item["clean_content"] == "公司 披露季度数据。"
    assert first_item["published_at"] == "2026-12-06T12:07:52+08:00"
    assert second_item["clean_content"] == "公司的其他消息。"
    assert second_item["published_at"] is None
    assert repeated.json()["inserted_count"] == keyword.json()["inserted_count"] == 0
    assert repeated.json()["duplicate_count"] == 2
    assert repeated.json()["items"] == data["items"]
    assert keyword.json()["items"] == [first_item]
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("SELECT count(*) FROM raw_intel").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM clean_intel").fetchone() == (2,)
        assert connection.execute("SELECT count(*) FROM intel_queries").fetchone() == (3,)


def test_upstream_failure_uses_only_matching_stored_records(monkeypatch, database) -> None:
    monkeypatch.setattr(EastmoneyNewsAdapter, "fetch", lambda *args, **kwargs: [article()])
    with TestClient(app) as client:
        initial = client.get("/api/v1/intel", params={"q": "600519"}).json()

        def unavailable(*args, **kwargs):
            raise httpx.ReadTimeout("upstream timeout")

        monkeypatch.setattr(EastmoneyNewsAdapter, "fetch", unavailable)
        cached = client.get("/api/v1/intel", params={"q": "贵州茅台"})
        cold = client.get("/api/v1/intel", params={"q": "另一关键词"})
    assert cached.status_code == 200
    assert cached.json()["status"] == "cached"
    assert cached.json()["fetched_count"] is None
    assert cached.json()["searched_at"] is None
    assert cached.json()["discarded_count"] is None
    assert cached.json()["duplicate_count"] is None
    assert cached.json()["items"] == initial["items"]
    assert cold.status_code == 502


def test_empty_source_and_blank_query_have_distinct_responses(monkeypatch, database) -> None:
    monkeypatch.setattr(EastmoneyNewsAdapter, "fetch", lambda *args, **kwargs: [])
    with TestClient(app) as client:
        empty = client.get("/api/v1/intel", params={"q": "无资讯"})
        blank = client.get("/api/v1/intel", params={"q": "  "})
    assert empty.status_code == 200
    assert empty.json()["status"] == "live"
    assert empty.json()["duplicate_count"] == 0
    assert empty.json()["items"] == []
    assert blank.status_code == 422
