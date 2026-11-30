"""Integration tests for FastAPI endpoints and exchange-wise reporting."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from reports.generate_report import generate_exchange_reports


def test_root_health_docs_and_market_assets_endpoints() -> None:
    client = TestClient(app)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json() == {
        "project": "HengSeng AI",
        "status": "running",
        "message": "Social Sentiment Price Prediction API",
        "docs": "/docs",
        "health": "/health",
    }

    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "Swagger UI" in docs_resp.text

    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["tracked_assets"] == 10

    assets_resp = client.get("/api/market/assets")
    assert assets_resp.status_code == 200
    assert assets_resp.json()["count"] == 10

    hk_resp = client.get("/api/market/assets?exchange=HKEX")
    assert hk_resp.status_code == 200
    assert hk_resp.json()["count"] == 5

    kr_resp = client.get("/api/market/assets?exchange=KRX")
    assert kr_resp.status_code == 200
    assert kr_resp.json()["count"] == 5


def test_exchange_report_generation() -> None:
    report = generate_exchange_reports(
        sentiment_summary=[
            {"ticker": "0700.HK", "mentions": 15, "weighted_sentiment": 0.45, "positive_ratio": 0.7, "negative_ratio": 0.2},
            {"ticker": "005930.KS", "mentions": 22, "weighted_sentiment": -0.25, "positive_ratio": 0.2, "negative_ratio": 0.6},
        ],
        predictions=[
            {"ticker": "0700.HK", "last_close": 410.0, "predicted_next_close": 415.0, "predicted_change_pct": 1.22},
            {"ticker": "005930.KS", "last_close": 58001.0, "predicted_next_close": 57500.0, "predicted_change_pct": -0.86},
        ],
        evaluations=[],
        save_files=False,
    )
    assert "HKEX" in report["exchanges"]
    assert "KRX" in report["exchanges"]
    assert report["exchanges"]["HKEX"]["ranked_by_mentions"][0]["ticker"] == "0700.HK"
    assert report["exchanges"]["KRX"]["ranked_by_mentions"][0]["ticker"] == "005930.KS"
