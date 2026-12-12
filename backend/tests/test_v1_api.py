from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_v1_health() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data_mode"] == "mixed"


def test_v1_search_by_code_and_name() -> None:
    by_code = client.get("/api/v1/stocks/search", params={"q": "600519"})
    assert by_code.status_code == 200
    assert by_code.json()["items"][0]["code"] == "600519"

    by_name = client.get("/api/v1/stocks/search", params={"q": "茅台"})
    assert by_name.status_code == 200
    assert any(item["code"] == "600519" for item in by_name.json()["items"])


def test_v1_quote_and_history_contract() -> None:
    quote = client.get("/api/v1/stocks/600519/quote")
    assert quote.status_code == 200
    assert quote.json()["name"] == "贵州茅台"

    history = client.get("/api/v1/stocks/600519/history", params={"range": "1M"})
    assert history.status_code == 200
    body = history.json()
    assert body["range"] == "1M"
    assert body["count"] == 30
    assert len(body["points"]) == 30


def test_v1_history_rejects_invalid_range() -> None:
    response = client.get("/api/v1/stocks/600519/history", params={"range": "2Y"})
    assert response.status_code == 422


def test_v1_unknown_quote_returns_404() -> None:
    response = client.get("/api/v1/stocks/999999/quote")
    assert response.status_code == 404
