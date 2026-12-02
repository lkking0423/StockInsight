import json
from pathlib import Path

from app.intel.eastmoney import EastmoneyNewsAdapter, _jsonp_payload, normalize_query


def test_normalize_query_accepts_code_forms() -> None:
    assert normalize_query("600519") == "600519"
    assert normalize_query("600519.SH") == "600519"
    assert normalize_query("SH600519") == "600519"
    assert normalize_query("贵州茅台") == "贵州茅台"


def test_jsonp_parser_accepts_callback_and_plain_json() -> None:
    assert _jsonp_payload('callback({"result": {"ok": 1}})') == {"result": {"ok": 1}}
    assert _jsonp_payload('{"result": {"ok": 1}}') == {"result": {"ok": 1}}


def test_clean_text_removes_highlight_tags() -> None:
    assert EastmoneyNewsAdapter._clean_text("<em>贵州茅台</em>&nbsp;公告") == "贵州茅台 公告"


def test_cp1_sample_has_required_real_record_fields() -> None:
    path = Path(__file__).resolve().parents[1] / "data" / "sample_raw_600519.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["source"] == "eastmoney_news"
    assert payload["count"] >= 10
    assert (path.parent / payload["raw_jsonp_file"]).is_file()
    for item in payload["items"][:10]:
        assert item["title"]
        assert item["published_at"]
        assert item["url"].startswith("http")
        assert item["raw_content"]
