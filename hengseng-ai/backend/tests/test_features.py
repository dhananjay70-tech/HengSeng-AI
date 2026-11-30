"""Unit tests for session alignment, technical S/R, feature engineering, ML, and evaluation."""

from __future__ import annotations

import numpy as np
import pandas as pd

from features.feature_engineering import COMBINED_FEATURES, build_feature_matrix, compute_rsi
from intelligence.support_resistance import calculate_technical_support_resistance
from models.evaluate import walk_forward_evaluate_asset
from models.predict import predict_next_session_for_asset
from models.train import train_asset_model
from processing.time_alignment import align_records_to_sessions


def _make_synthetic_prices(ticker: str = "0700.HK", n_days: int = 45) -> pd.DataFrame:
    dates = pd.bdate_range("2026-09-01", periods=n_days, tz="Asia/Hong_Kong")
    rng = np.random.default_rng(7)
    closes = 400.0 + np.cumsum(rng.normal(0.3, 2.0, size=n_days))
    return pd.DataFrame(
        {
            "ticker": ticker,
            "exchange": "HKEX",
            "currency": "HKD",
            "session_date": [d.strftime("%Y-%m-%d") for d in dates],
            "market_close_utc": [d.replace(hour=16, minute=0).tz_convert("UTC").isoformat() for d in dates],
            "open": closes - 1.0,
            "high": closes + 2.5,
            "low": closes - 2.5,
            "close": closes,
            "volume": rng.integers(1_000_000, 5_000_000, size=n_days),
        }
    )


def test_session_alignment_prevents_lookahead() -> None:
    prices = _make_synthetic_prices(n_days=5)
    first_close_utc = pd.Timestamp(prices.iloc[0]["market_close_utc"])
    after_first_close = (first_close_utc + pd.Timedelta(minutes=30)).isoformat()
    after_last_close = (pd.Timestamp(prices.iloc[-1]["market_close_utc"]) + pd.Timedelta(hours=2)).isoformat()

    social = pd.DataFrame(
        [
            {"ticker": "0700.HK", "timestamp_utc": after_first_close, "text": "Post after close 0"},
            {"ticker": "0700.HK", "timestamp_utc": after_last_close, "text": "Post after final close"},
        ]
    )
    aligned = align_records_to_sessions(social, prices, timestamp_col="timestamp_utc")
    assert aligned.iloc[0]["session_date"] == prices.iloc[1]["session_date"]
    assert aligned.iloc[1]["session_date"] == "NEXT_SESSION"


def test_technical_support_resistance_and_rsi() -> None:
    prices = _make_synthetic_prices(n_days=30)
    sr = calculate_technical_support_resistance(prices)
    assert sr["technical_support"] is not None
    assert sr["technical_resistance"] is not None
    assert sr["technical_support"] < sr["technical_resistance"]

    rsi = compute_rsi(prices["close"], period=14)
    assert ((rsi >= 0.0) & (rsi <= 100.0)).all()


def test_feature_matrix_train_predict_and_walk_forward() -> None:
    prices = _make_synthetic_prices(n_days=45)
    social = pd.DataFrame(
        [
            {
                "ticker": "0700.HK",
                "session_date": prices.iloc[10]["session_date"],
                "positive": 0.8,
                "negative": 0.1,
                "neutral": 0.1,
                "sentiment_score": 0.7,
                "engagement_weight": 5.0,
            }
        ]
    )
    features = build_feature_matrix(prices, social_df=social, news_df=None, save_processed=False)
    assert len(features) == 45
    for col in COMBINED_FEATURES:
        assert col in features.columns
    assert pd.isna(features.iloc[-1]["target_next_close"])

    model = train_asset_model(features, ticker="0700.HK", variant="combined", save_artifact=False)
    assert model is not None

    pred = predict_next_session_for_asset(features, ticker="0700.HK", variant="combined", model=model)
    assert pred is not None
    assert pred["ticker"] == "0700.HK"
    assert pred["predicted_next_close"] > 0

    eval_res = walk_forward_evaluate_asset(features, ticker="0700.HK", variant="combined", min_train_size=25, step_size=3)
    assert eval_res["status"] == "evaluated"
    assert eval_res["n_predictions"] > 0
    assert "mae" in eval_res["metrics"]
    assert "directional_accuracy" in eval_res["metrics"]
