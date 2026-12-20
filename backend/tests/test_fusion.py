import math
from datetime import datetime, timedelta
from urllib.parse import urlparse

from app.main import app
from fastapi.testclient import TestClient

client = TestClient(app)
BASE = "/api/v1/fusion"


def test_evidence_and_attribution_for_all_cases():
    stocks = client.get(BASE).json()
    assert len(stocks) == 27
    assert client.get(BASE + "/600519").status_code == 404
    missing = 0
    for stock in stocks:
        case = client.get(BASE + "/" + stock["code"]).json()
        x = case["x"]
        assert x["code"] == stock["code"] and case["name"] == stock["name"]
        cutoff = datetime.fromisoformat(x["day"] + " 15:00:00")
        assert case["bar"]["time"] == x["day"]
        assert len(case["paths"]) == 4 and all(len(p) == 5 for p in case["paths"])
        assert len({a["url"] for a in case["items"]}) == len(case["items"])
        for a in case["items"]:
            assert urlparse(a["url"]).hostname.endswith(".eastmoney.com")
            assert cutoff - timedelta(days=7) < datetime.fromisoformat(a["time"]) <= cutoff
            assert -1 <= a["score"] <= 1 and 0 < a["weight"] <= 1
        assert math.isclose(
            case["score"], 1 / (1 + math.exp(-case["bias"] - sum(case["effects"].values())))
        )
        if x["missing"]:
            missing += 1
            assert case["score"] == case["masked"] and not case["items"]
            assert "缺失" in case["report"]["lead"]
    assert missing > 0


def test_real_folds_and_report():
    case = client.get(BASE + "/002594").json()
    assert case["mode"] == "historical_snapshot" and case["scenario"]["n"] == 64
    study = case["study"]
    assert sum(f["size"] for f in study["folds"]) == study["evaluated"] == 1215
    assert all(f["trainEnd"] < f["labelEnd"] < f["start"] <= f["end"] for f in study["folds"])
    assert study["mature"] == case["x"]["day"] and study["end"] < study["mature"]
    assert len(study["tree"]) == len(study["logit"]) == 6
    response = client.get(BASE + "/002594/report")
    assert "attachment" in response.headers["content-disposition"]
    assert all(
        token in response.text
        for token in [
            case["items"][0]["url"],
            "比亚迪",
            "融合逻辑",
            "滚动验证",
            "未经概率校准",
            f"{case['score']:.2%}",
            f"{study['tree']['full']['auc']:.4f}",
        ]
    )
    assert client.get(BASE + "/600519/report").status_code == 404
