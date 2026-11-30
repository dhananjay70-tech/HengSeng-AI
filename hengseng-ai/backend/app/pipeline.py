"""End-to-end pipeline orchestrator connecting ingestion, NLP, ML, reporting, and DB."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from config.assets import ASSETS
from config.settings import PREDICTIONS_DATA_DIR, PROCESSED_DATA_DIR, REPORTS_OUTPUT_DIR, ensure_package_init
from features.feature_engineering import build_feature_matrix
from ingestion.apify_scraper import ApifySocialScraper
from ingestion.exa_news import ExaNewsIngestor
from ingestion.price_data import fetch_all_prices
from intelligence.direction import classify_direction
from intelligence.position_extraction import GeminiIntelligenceExtractor
from intelligence.sentiment import (
    FinBERTSentimentAnalyzer,
    aggregate_weighted_sentiment,
    score_news_dataframe,
    score_social_dataframe,
)
from intelligence.support_resistance import calculate_technical_support_resistance
from models.evaluate import compare_variants_for_all_assets
from models.predict import predict_all_assets
from models.train import train_all_assets
from processing.clean_data import clean_news_articles, clean_price_data, clean_social_posts
from processing.time_alignment import align_records_to_sessions
from reports.generate_report import generate_exchange_reports

logger = logging.getLogger(__name__)


def run_full_pipeline(
    days_back: int = 10,
    price_period: str = "6mo",
    run_finbert: bool = True,
    run_gemini: bool = False,
    run_evaluation: bool = True,
    persist_db: bool = False,
    gemini_max_posts: int = 20,
) -> Dict[str, Any]:
    """Execute Phases 1–11 end-to-end and persist processed/prediction artifacts."""
    ensure_package_init()
    as_of_utc = datetime.now(timezone.utc)

    # Phase 1: Apify social scraping
    apify_scraper = ApifySocialScraper()
    raw_social = apify_scraper.scrape_recent_posts(days_back=days_back, as_of_utc=as_of_utc, save_raw=True)

    # Phase 2: Exa news ingestion
    exa_ingestor = ExaNewsIngestor()
    raw_news = exa_ingestor.fetch_all_assets_news(days_back=days_back, as_of_utc=as_of_utc, save_raw=True)

    # Phase 3: yfinance stock price ingestion
    raw_prices = fetch_all_prices(period=price_period, save_raw=True)

    # Phase 4: Cleaning & session alignment
    prices_df = clean_price_data(raw_prices, save_processed=True)
    social_df = clean_social_posts(raw_social, save_processed=True)
    news_df = clean_news_articles(raw_news, save_processed=True)

    if not social_df.empty and not prices_df.empty:
        social_df = align_records_to_sessions(
            social_df, prices_df, timestamp_col="timestamp_utc", output_filename="social_aligned.csv"
        )
    if not news_df.empty and not prices_df.empty:
        news_df = align_records_to_sessions(
            news_df, prices_df, timestamp_col="published_at_utc", output_filename="news_aligned.csv"
        )

    # Phase 5: FinBERT sentiment analysis
    if run_finbert and (not social_df.empty or not news_df.empty):
        analyzer = FinBERTSentimentAnalyzer()
        if not social_df.empty:
            social_df = score_social_dataframe(social_df, analyzer=analyzer)
            social_df.to_csv(PROCESSED_DATA_DIR / "social_scored.csv", index=False)
        if not news_df.empty:
            news_df = score_news_dataframe(news_df, analyzer=analyzer)
            news_df.to_csv(PROCESSED_DATA_DIR / "news_scored.csv", index=False)

    # Phase 6: Gemini extraction + verified technical S/R
    gemini_extractions: List[Dict[str, Any]] = []
    if run_gemini and not social_df.empty:
        extractor = GeminiIntelligenceExtractor()
        for _, row in social_df.head(gemini_max_posts).iterrows():
            extracted = extractor.extract_from_post(str(row["text"]), ticker=str(row["ticker"]))
            gemini_extractions.append(
                {
                    "post_id": row["post_id"],
                    "ticker": row["ticker"],
                    **extracted.model_dump(),
                }
            )
        (PROCESSED_DATA_DIR / "gemini_extractions.json").write_text(
            json.dumps(gemini_extractions, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    sentiment_summary: List[Dict[str, Any]] = []
    for asset in ASSETS:
        asset_social = social_df[social_df["ticker"] == asset.ticker] if not social_df.empty else pd.DataFrame()
        asset_news = news_df[news_df["ticker"] == asset.ticker] if not news_df.empty else pd.DataFrame()
        asset_prices = prices_df[prices_df["ticker"] == asset.ticker] if not prices_df.empty else pd.DataFrame()

        if not asset_social.empty and "sentiment_score" in asset_social.columns:
            agg = aggregate_weighted_sentiment(asset_social)
        else:
            agg = aggregate_weighted_sentiment(pd.DataFrame())

        news_sent = (
            float(asset_news["sentiment_score"].mean())
            if not asset_news.empty and "sentiment_score" in asset_news.columns
            else 0.0
        )
        direction = classify_direction(agg["weighted_sentiment"], agg["positive_ratio"], agg["negative_ratio"])
        tech_sr = calculate_technical_support_resistance(asset_prices)

        sentiment_summary.append(
            {
                "ticker": asset.ticker,
                "name": asset.name,
                "exchange": asset.exchange,
                **agg,
                "news_sentiment": round(news_sent, 4),
                "news_count": len(asset_news),
                "direction": direction,
                **tech_sr,
            }
        )

    (PROCESSED_DATA_DIR / "sentiment_summary.json").write_text(
        json.dumps(sentiment_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Phase 7: Feature engineering
    features_df = build_feature_matrix(prices_df=prices_df, social_df=social_df, news_df=news_df, save_processed=True)

    # Phase 8 & 9: XGBoost training & next-session prediction
    train_all_assets(features_df=features_df, save_artifact=True)
    predictions = predict_all_assets(features_df=features_df, variant="combined", save_predictions=True)

    # Phase 10: Walk-forward evaluation
    evaluations: List[Dict[str, Any]] = []
    if run_evaluation and not features_df.empty:
        evaluations = compare_variants_for_all_assets(features_df=features_df, save_results=True)

    # Reports
    report = generate_exchange_reports(
        sentiment_summary=sentiment_summary,
        predictions=predictions,
        evaluations=evaluations,
        save_files=True,
    )

    if persist_db:
        _persist_results_to_db(prices_df=prices_df, predictions=predictions, evaluations=evaluations)

    return {
        "status": "completed",
        "as_of_utc": as_of_utc.isoformat(),
        "counts": {
            "social_posts": len(social_df),
            "news_articles": len(news_df),
            "price_rows": len(prices_df),
            "feature_rows": len(features_df),
            "predictions": len(predictions),
            "evaluations": len(evaluations),
            "gemini_extractions": len(gemini_extractions),
        },
        "report_path": str(REPORTS_OUTPUT_DIR / "latest_report.json"),
        "predictions_path": str(PREDICTIONS_DATA_DIR / "latest_predictions.json"),
        "report_exchanges": list(report.get("exchanges", {}).keys()),
    }


def _persist_results_to_db(
    prices_df: pd.DataFrame,
    predictions: List[Dict[str, Any]],
    evaluations: List[Dict[str, Any]],
) -> None:
    """Persist pipeline outputs to PostgreSQL when enabled."""
    from app.database import SessionLocal, init_db
    from app.db_models import ModelEvaluation, Prediction, PriceHistory, seed_assets

    init_db()
    with SessionLocal() as db:
        seed_assets(db)

        if not prices_df.empty:
            for _, row in prices_df.iterrows():
                exists = (
                    db.query(PriceHistory)
                    .filter_by(ticker=str(row["ticker"]), session_date=str(row["session_date"]))
                    .first()
                )
                if not exists:
                    db.add(
                        PriceHistory(
                            ticker=str(row["ticker"]),
                            exchange=str(row.get("exchange", "")),
                            session_date=str(row["session_date"]),
                            market_close_utc=pd.Timestamp(row["market_close_utc"]).to_pydatetime(),
                            open=float(row["open"]) if pd.notna(row.get("open")) else None,
                            high=float(row["high"]) if pd.notna(row.get("high")) else None,
                            low=float(row["low"]) if pd.notna(row.get("low")) else None,
                            close=float(row["close"]),
                            volume=float(row["volume"]) if pd.notna(row.get("volume")) else None,
                        )
                    )

        for pred in predictions:
            db.add(
                Prediction(
                    ticker=pred["ticker"],
                    as_of_session_date=pred["as_of_session_date"],
                    last_close=float(pred["last_close"]),
                    predicted_next_close=float(pred["predicted_next_close"]),
                    predicted_change_pct=float(pred["predicted_change_pct"]),
                    predicted_direction=pred["predicted_direction"],
                    model_variant=pred["model_variant"],
                )
            )

        for ev in evaluations:
            metrics = ev.get("metrics") or {}
            db.add(
                ModelEvaluation(
                    ticker=ev["ticker"],
                    variant=ev["variant"],
                    status=ev["status"],
                    n_observations=int(ev.get("n_observations", 0)),
                    n_predictions=int(ev.get("n_predictions", 0)),
                    mae=metrics.get("mae"),
                    rmse=metrics.get("rmse"),
                    mape=metrics.get("mape"),
                    directional_accuracy=metrics.get("directional_accuracy"),
                    beats_baseline_mae=ev.get("beats_baseline_mae"),
                )
            )

        db.commit()
        logger.info("Persisted pipeline results to PostgreSQL.")
