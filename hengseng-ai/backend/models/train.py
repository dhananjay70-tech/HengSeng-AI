"""Phase 8: Per-asset XGBoost training for price-only, sentiment-only, and combined models."""

from __future__ import annotations

import logging
import pickle
from pathlib import Path
from typing import Dict, List, Literal, Optional, Tuple

import pandas as pd
from sklearn.linear_model import LinearRegression
from xgboost import XGBRegressor

from config.settings import MODELS_ARTIFACT_DIR
from features.feature_engineering import COMBINED_FEATURES, PRICE_FEATURES, SENTIMENT_FEATURES

logger = logging.getLogger(__name__)

ModelVariant = Literal["price_only", "sentiment_only", "combined"]

VARIANT_FEATURES: Dict[ModelVariant, List[str]] = {
    "price_only": PRICE_FEATURES,
    "sentiment_only": SENTIMENT_FEATURES,
    "combined": COMBINED_FEATURES,
}


def get_feature_columns(variant: ModelVariant) -> List[str]:
    """Return ordered feature column list for a model variant."""
    return list(VARIANT_FEATURES[variant])


def build_xgb_regressor(random_state: int = 42) -> XGBRegressor:
    """Create a regularized XGBoost regressor suitable for daily financial time series."""
    return XGBRegressor(
        n_estimators=150,
        max_depth=3,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        reg_alpha=0.1,
        reg_lambda=1.0,
        random_state=random_state,
        n_jobs=1,
    )


def build_linear_regressor() -> LinearRegression:
    """Create a scikit-learn Linear Regression baseline model."""
    return LinearRegression()


def chronological_train_test_split(
    df: pd.DataFrame,
    test_ratio: float = 0.2,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Split a sorted time-series DataFrame chronologically without shuffling."""
    ordered = df.sort_values("session_date").reset_index(drop=True)
    split_idx = max(1, int(len(ordered) * (1.0 - test_ratio)))
    return ordered.iloc[:split_idx].copy(), ordered.iloc[split_idx:].copy()


def train_asset_model(
    asset_features_df: pd.DataFrame,
    ticker: str,
    variant: ModelVariant = "combined",
    save_artifact: bool = True,
) -> Optional[XGBRegressor]:
    """Train an XGBRegressor for a single asset using chronological labeled rows."""
    labeled = asset_features_df.dropna(subset=["target_next_close"]).sort_values("session_date")
    if len(labeled) < 15:
        logger.warning("Insufficient labeled rows (%d) to train %s (%s).", len(labeled), ticker, variant)
        return None

    feature_cols = get_feature_columns(variant)
    X = labeled[feature_cols].astype(float)
    y = labeled["target_next_close"].astype(float)

    model = build_xgb_regressor()
    model.fit(X, y)

    if save_artifact:
        safe_ticker = ticker.replace(".", "_")
        artifact_path = MODELS_ARTIFACT_DIR / f"xgb_{safe_ticker}_{variant}.pkl"
        with open(artifact_path, "wb") as f:
            pickle.dump({"model": model, "features": feature_cols, "ticker": ticker, "variant": variant}, f)
        logger.info("Saved trained model to %s", artifact_path)

    return model


def train_all_assets(
    features_df: pd.DataFrame,
    variants: Tuple[ModelVariant, ...] = ("price_only", "sentiment_only", "combined"),
    save_artifact: bool = True,
) -> Dict[str, Dict[ModelVariant, XGBRegressor]]:
    """Train separate XGBoost models for each asset and requested variant."""
    trained: Dict[str, Dict[ModelVariant, XGBRegressor]] = {}
    if features_df is None or features_df.empty:
        return trained

    for ticker, group in features_df.groupby("ticker"):
        t_str = str(ticker)
        trained[t_str] = {}
        for variant in variants:
            model = train_asset_model(group, ticker=t_str, variant=variant, save_artifact=save_artifact)
            if model is not None:
                trained[t_str][variant] = model
    return trained


def load_asset_model(ticker: str, variant: ModelVariant = "combined") -> Optional[XGBRegressor]:
    """Load a previously saved XGBoost model artifact for an asset."""
    safe_ticker = ticker.replace(".", "_")
    artifact_path: Path = MODELS_ARTIFACT_DIR / f"xgb_{safe_ticker}_{variant}.pkl"
    if not artifact_path.exists():
        return None
    with open(artifact_path, "rb") as f:
        payload = pickle.load(f)
    return payload.get("model")
