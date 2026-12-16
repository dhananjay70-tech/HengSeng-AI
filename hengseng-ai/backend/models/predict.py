"""Phase 9: Next trading-session closing price prediction."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from config.assets import get_asset
from config.settings import PREDICTIONS_DATA_DIR
from models.train import ModelVariant, get_feature_columns, load_asset_model, train_asset_model

logger = logging.getLogger(__name__)


def predict_next_session_for_asset(
    asset_features_df: pd.DataFrame,
    ticker: str,
    variant: ModelVariant = "combined",
    model=None,
) -> Optional[Dict[str, Any]]:
    """Predict the next trading-session closing price using the latest session's features."""
    if asset_features_df is None or asset_features_df.empty:
        return None

    ordered = asset_features_df.sort_values("session_date").reset_index(drop=True)
    latest_row = ordered.iloc[-1]

    estimator = model or load_asset_model(ticker=ticker, variant=variant)
    if estimator is None:
        estimator = train_asset_model(ordered, ticker=ticker, variant=variant, save_artifact=True)
    if estimator is None:
        return None

    feature_cols = get_feature_columns(variant)
    X_latest = ordered.iloc[[-1]][feature_cols].astype(float)
    pred_close = float(estimator.predict(X_latest)[0])
    last_close = float(latest_row["close"])
    change_pct = ((pred_close - last_close) / last_close * 100.0) if last_close else 0.0

    if change_pct > 0.25:
        direction = "bullish"
    elif change_pct < -0.25:
        direction = "bearish"
    else:
        direction = "sideways"

    asset_cfg = get_asset(ticker)
    return {
        "ticker": ticker,
        "asset_name": asset_cfg.name if asset_cfg else ticker,
        "exchange": asset_cfg.exchange if asset_cfg else str(latest_row.get("exchange", "")),
        "currency": asset_cfg.currency if asset_cfg else str(latest_row.get("currency", "")),
        "as_of_session_date": str(latest_row["session_date"]),
        "last_close": round(last_close, 4),
        "predicted_next_close": round(pred_close, 4),
        "predicted_change_pct": round(change_pct, 4),
        "predicted_direction": direction,
        "model_variant": variant,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        # Feature snapshot used for this prediction (latest session row).
        "feature_timestamp_utc": str(latest_row.get("market_close_utc", latest_row["session_date"])),
        "social_sentiment_score": round(float(latest_row.get("social_sentiment_score", 0.0) or 0.0), 4),
        "news_sentiment_score": round(float(latest_row.get("news_sentiment_score", 0.0) or 0.0), 4),
        "social_mentions": int(latest_row.get("social_mentions", 0) or 0),
        "news_count": int(latest_row.get("news_count", 0) or 0),
        "status": "generated",
    }


def predict_all_assets(
    features_df: pd.DataFrame,
    variant: ModelVariant = "combined",
    save_predictions: bool = True,
) -> List[Dict[str, Any]]:
    """Generate next-session closing price predictions for all assets in feature matrix."""
    if features_df is None or features_df.empty:
        return []

    predictions: List[Dict[str, Any]] = []
    for ticker, group in features_df.groupby("ticker"):
        pred = predict_next_session_for_asset(group, ticker=str(ticker), variant=variant)
        if pred is not None:
            predictions.append(pred)

    if save_predictions and predictions:
        out_path = PREDICTIONS_DATA_DIR / "latest_predictions.json"
        out_path.write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved %d predictions to %s", len(predictions), out_path)

    return predictions
