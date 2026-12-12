from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_contract() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "stockinsight-api"
    assert body["data_mode"] == "mixed"


def test_known_stock_returns_complete_mock_payload() -> None:
    response = client.get("/api/stock/600519")
    assert response.status_code == 200
    body = response.json()

    required = {
        "code",
        "name",
        "price",
        "change_percent",
        "volume",
        "history",
        "is_mock",
        "disclaimer",
    }
    assert required <= body.keys()
    assert body["code"] == "600519"
    assert body["name"] == "贵州茅台"
    assert body["is_mock"] is True
    assert body["data_source"] == "SIMULATED_DEMO_DATA"
    assert "模拟数据" in body["disclaimer"]
    assert len(body["history"]) == 90
    assert body["history"][-1]["close"] == body["price"]
    assert all(point["date"] and point["close"] > 0 for point in body["history"])


def test_suffix_and_prefix_codes_are_normalized() -> None:
    for code in ("600519.SH", "sh600519", " 600519 "):
        response = client.get(f"/api/stock/{code.strip()}")
        assert response.status_code == 200, code
        assert response.json()["code"] == "600519"


def test_unknown_code_returns_friendly_404() -> None:
    response = client.get("/api/stock/999999")
    assert response.status_code == 404
    detail = response.json()["detail"]
    assert detail["error"] == "stock_not_found"
    assert "未找到股票代码" in detail["message"]
    assert detail["suggestions"]


def test_malformed_code_returns_404_not_500() -> None:
    for code in ("abc", "12345", "600519.XX"):
        response = client.get(f"/api/stock/{code}")
        assert response.status_code == 404, code


def test_cors_allows_local_vite_origin() -> None:
    response = client.get(
        "/api/stock/000001",
        headers={"Origin": "http://localhost:5173"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_preflight_for_get() -> None:
    response = client.options(
        "/api/stock/000001",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_demo_universe_is_explicitly_mock() -> None:
    response = client.get("/api/stocks")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 10
    assert body["is_mock"] is True
    assert len({item["code"] for item in body["items"]}) == 10
