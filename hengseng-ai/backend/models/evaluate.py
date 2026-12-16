"""Phase 10: Walk-forward chronological validation and baseline comparison."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from config.settings import PREDICTIONS_DATA_DIR
from features.feature_engineering import COMBINED_FEATURES
from models.train import ModelVariant, build_xgb_regressor, get_feature_columns

logger = logging.getLogger(__name__)

LINEAR_VARIANT = "combined_linear"


def _build_estimator(variant: str):
    """Return the estimator for a variant; 'combined_linear' uses Linear Regression."""
    if variant == LINEAR_VARIANT:
        return LinearRegression()
    return build_xgb_regressor()


def _feature_columns_for(variant: str) -> List[str]:
    if variant == LINEAR_VARIANT:
        return list(COMBINED_FEATURES)
    return get_feature_columns(variant)  # type: ignore[arg-type]


def compute_regression_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    last_close: np.ndarray,
) -> Dict[str, float]:
    """Compute MAE, RMSE, MAPE, and directional accuracy."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))

    nonzero = y_true != 0
    mape = float(np.mean(np.abs((y_true[nonzero] - y_pred[nonzero]) / y_true[nonzero])) * 100.0) if np.any(nonzero) else 0.0

    actual_dir = np.sign(y_true - last_close)
    pred_dir = np.sign(y_pred - last_close)
    directional_accuracy = float(np.mean(actual_dir == pred_dir) * 100.0)

    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape": round(mape, 4),
        "directional_accuracy": round(directional_accuracy, 2),
    }


def walk_forward_evaluate_asset(
    asset_features_df: pd.DataFrame,
    ticker: str,
    variant: str = "combined",
    min_train_size: int = 25,
    step_size: int = 1,
) -> Dict[str, Any]:
    """
    Perform expanding-window walk-forward validation for a single asset.

    At each step t >= min_train_size, trains strictly on rows [0 : t] and predicts row t,
    preventing any look-ahead bias or data leakage.
    """
    labeled = asset_features_df.dropna(subset=["target_next_close"]).sort_values("session_date").reset_index(drop=True)
    n_rows = len(labeled)
    if n_rows <= min_train_size:
        return {
            "ticker": ticker,
            "variant": variant,
            "status": "insufficient_data",
            "n_observations": n_rows,
            "n_predictions": 0,
            "metrics": None,
            "baseline_metrics": None,
        }

    feature_cols = _feature_columns_for(variant)
    y_true_list: List[float] = []
    y_pred_list: List[float] = []
    last_close_list: List[float] = []

    for idx in range(min_train_size, n_rows, step_size):
        train_slice = labeled.iloc[:idx]
        test_row = labeled.iloc[[idx]]

        model = _build_estimator(variant)
        model.fit(train_slice[feature_cols].astype(float), train_slice["target_next_close"].astype(float))
        pred = float(model.predict(test_row[feature_cols].astype(float))[0])

        y_true_list.append(float(test_row["target_next_close"].iloc[0]))
        y_pred_list.append(pred)
        last_close_list.append(float(test_row["close"].iloc[0]))

    y_true = np.array(y_true_list, dtype=float)
    y_pred = np.array(y_pred_list, dtype=float)
    last_close = np.array(last_close_list, dtype=float)

    model_metrics = compute_regression_metrics(y_true, y_pred, last_close)
    baseline_metrics = compute_regression_metrics(y_true, last_close, last_close)

    return {
        "ticker": ticker,
        "variant": variant,
        "status": "evaluated",
        "n_observations": n_rows,
        "n_predictions": len(y_true_list),
        "metrics": model_metrics,
        "baseline_metrics": baseline_metrics,
        "beats_baseline_mae": model_metrics["mae"] < baseline_metrics["mae"],
        "beats_baseline_rmse": model_metrics["rmse"] < baseline_metrics["rmse"],
    }


def compare_variants_for_all_assets(
    features_df: pd.DataFrame,
    variants: Tuple[str, ...] = ("price_only", "sentiment_only", "combined", LINEAR_VARIANT),
    min_train_size: int = 25,
    save_results: bool = True,
) -> List[Dict[str, Any]]:
    """Run walk-forward evaluation across all assets and model variants."""
    if features_df is None or features_df.empty:
        return []

    results: List[Dict[str, Any]] = []
    for ticker, group in features_df.groupby("ticker"):
        for variant in variants:
            res = walk_forward_evaluate_asset(
                asset_features_df=group,
                ticker=str(ticker),
                variant=variant,
                min_train_size=min_train_size,
            )
            results.append(res)

    if save_results and results:
        out_path = PREDICTIONS_DATA_DIR / "walk_forward_evaluations.json"
        out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        logger.info("Saved %d walk-forward evaluations to %s", len(results), out_path)

    return results
