"""Phase 12: FastAPI application exposing market, sentiment, prediction, and report APIs."""

from __future__ import annotations

import json
import os
import certifi
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from pymongo import MongoClient
from contextlib import asynccontextmanager
from pymongo import MongoClient
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.pipeline import run_full_pipeline
from config.assets import ASSETS, get_asset, get_assets_by_exchange
from config.settings import (
    PREDICTIONS_DATA_DIR,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    REPORTS_OUTPUT_DIR,
    get_settings,
    setup_logging,
)
from ingestion.price_data import fetch_asset_prices

setup_logging()
logger = logging.getLogger(__name__)
settings = get_settings()

# Lifespan handler to connect to MongoDB on startup
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Connect to MongoDB using the MONGODB_URI env variable.
    The client is stored on ``app.state.mongo_client`` for later use.
    """
    # Prefer explicit MONGODB_URI; fallback to the legacy DATABASE_URL if not set.
    mongo_uri = os.getenv("MONGODB_URI") or os.getenv("DATABASE_URL")
    app.state.mongo_connected = False
    if not mongo_uri:
        # MongoDB is optional: persistence uses PostgreSQL via SQLAlchemy.
        logger.warning("MONGODB_URI not set; MongoDB connectivity disabled.")
        app.state.mongo_client = None
        try:
            yield
        finally:
            pass
        return
    # Create a MongoClient with proper TLS CA certificates (required for Atlas).
    try:
        client = MongoClient(mongo_uri, tlsCAFile=certifi.where(), serverSelectionTimeoutMS=5000)
        # Verify connection.
        client.admin.command("ping")
        print("data base connected")
        app.state.mongo_client = client
        app.state.mongo_connected = True
    except Exception as exc:  # noqa: BLE001
        logger.warning("MongoDB connection failed (%s); continuing without Mongo.", exc)
        app.state.mongo_client = None
        app.state.mongo_connected = False
        try:
            yield
        finally:
            pass
        return
    try:
        yield
    finally:
        client.close()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="HengSeng AI Social Sentiment & Next-Session Stock Price Prediction API",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        *settings.cors_origins,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PipelineRunRequest(BaseModel):
    """Request body for triggering the end-to-end intelligence pipeline."""

    days_back: int = Field(default=10, ge=1, le=30)
    price_period: str = Field(default="6mo")
    run_finbert: bool = Field(default=True)
    run_gemini: bool = Field(default=False)
    run_evaluation: bool = Field(default=True)
    persist_db: bool = Field(default=False)


def _read_json_if_exists(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        logger.error("Failed reading JSON from %s: %s", path, exc)
        return default


@app.get("/")
def root() -> Dict[str, str]:
    """Root endpoint providing API metadata and navigation links."""
    return {
        "project": "HengSeng AI",
        "status": "running",
        "message": "Social Sentiment Price Prediction API",
        "docs": "/docs",
        "health": "/health",
    }


def _exchange_session_status(exchange: str) -> Dict[str, Any]:
    """Compute live open/closed status for an exchange from asset session config."""
    exchange_assets = [a for a in ASSETS if a.exchange == exchange]
    if not exchange_assets:
        return {"open": False, "local_time": None, "timezone": None, "session": None}
    cfg = exchange_assets[0]
    now_local = datetime.now(ZoneInfo(cfg.timezone))
    open_h, open_m = map(int, cfg.market_open_local.split(":"))
    close_h, close_m = map(int, cfg.market_close_local.split(":"))
    minutes = now_local.hour * 60 + now_local.minute
    is_open = (
        now_local.weekday() < 5
        and open_h * 60 + open_m <= minutes < close_h * 60 + close_m
    )
    return {
        "open": is_open,
        "local_time": now_local.strftime("%H:%M"),
        "timezone": cfg.timezone,
        "session": f"{cfg.market_open_local}-{cfg.market_close_local}",
    }


def _latest_file_mtime(directory: Path, pattern: str) -> Optional[str]:
    """Return ISO mtime of the newest file matching a glob pattern, or None."""
    files = sorted(directory.glob(pattern), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return None
    return datetime.fromtimestamp(files[0].stat().st_mtime, tz=timezone.utc).isoformat()


def _data_freshness() -> Dict[str, Any]:
    """Report timestamps of the most recent successful ingestion/model artifacts."""
    preds: List[Dict[str, Any]] = _read_json_if_exists(PREDICTIONS_DATA_DIR / "latest_predictions.json", [])
    latest_pred_at = max((p.get("generated_at_utc", "") for p in preds), default=None) or None

    # Latest price session across processed prices.
    latest_price_session = None
    prices_path = PROCESSED_DATA_DIR / "prices_cleaned.csv"
    if prices_path.exists():
        try:
            df = pd.read_csv(prices_path, usecols=["session_date"])
            latest_price_session = str(df["session_date"].max())
        except Exception:  # noqa: BLE001
            latest_price_session = None

    social_raw_at = _latest_file_mtime(RAW_DATA_DIR, "social_raw_*.json")
    social_scored_path = PROCESSED_DATA_DIR / "social_scored.csv"
    social_aligned_path = PROCESSED_DATA_DIR / "social_aligned.csv"
    social_last_ingestion = None
    for path in (social_scored_path, social_aligned_path):
        if path.exists():
            social_last_ingestion = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
            break
    if social_last_ingestion is None:
        social_last_ingestion = social_raw_at

    news_scored_path = PROCESSED_DATA_DIR / "news_scored.csv"
    news_last_ingestion = None
    if news_scored_path.exists():
        news_last_ingestion = datetime.fromtimestamp(news_scored_path.stat().st_mtime, tz=timezone.utc).isoformat()
    else:
        news_last_ingestion = _latest_file_mtime(RAW_DATA_DIR, "news_raw_*.json")

    return {
        "last_social_ingestion_utc": social_last_ingestion,
        "last_news_ingestion_utc": news_last_ingestion,
        "last_price_ingestion_utc": _latest_file_mtime(RAW_DATA_DIR, "prices_raw.csv"),
        "latest_price_session": latest_price_session,
        "latest_prediction_at_utc": latest_pred_at,
    }


@app.get("/health")
def health_check() -> Dict[str, Any]:
    """Liveness, configuration, integration, and data-freshness health check."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.environment,
        "tracked_assets": len(ASSETS),
        "market_sessions": {
            "HKEX": _exchange_session_status("HKEX"),
            "KRX": _exchange_session_status("KRX"),
        },
        "mongo_connected": bool(getattr(app.state, "mongo_connected", False)),
        "integrations": {
            "apify_configured": bool(settings.apify_api_token),
            "exa_configured": bool(settings.exa_api_key),
            "gemini_configured": bool(settings.gemini_api_key),
        },
        "data_freshness": _data_freshness(),
    }


@app.get("/api/market/assets")
def list_market_assets(exchange: Optional[str] = Query(default=None, description="Filter by HKEX or KRX")) -> Dict[str, Any]:
    """List all tracked HKEX and KRX assets."""
    selected = get_assets_by_exchange(exchange) if exchange else list(ASSETS)
    return {
        "count": len(selected),
        "assets": [
            {
                "ticker": a.ticker,
                "name": a.name,
                "exchange": a.exchange,
                "market": a.market,
                "timezone": a.timezone,
                "currency": a.currency,
                "social_sources": list(a.social_sources),
            }
            for a in selected
        ],
    }


@app.get("/api/market/prices")
def get_market_prices(
    ticker: Optional[str] = Query(default=None, description="Canonical ticker e.g. 0700.HK"),
    limit: int = Query(default=60, ge=1, le=500),
) -> Dict[str, Any]:
    """Return historical OHLCV prices from processed/raw store (or fetch on demand for a ticker)."""
    if ticker and get_asset(ticker) is None:
        raise HTTPException(status_code=404, detail=f"Unknown ticker: {ticker}")

    processed_path = PROCESSED_DATA_DIR / "prices_cleaned.csv"
    raw_path = RAW_DATA_DIR / "prices_raw.csv"
    source_path = processed_path if processed_path.exists() else raw_path

    if source_path.exists():
        df = pd.read_csv(source_path)
    elif ticker:
        asset_cfg = get_asset(ticker)
        assert asset_cfg is not None
        df = fetch_asset_prices(asset_cfg, period="3mo")
    else:
        return {"count": 0, "prices": []}

    if ticker and not df.empty:
        df = df[df["ticker"] == ticker]

    if not df.empty:
        df = df.sort_values(["ticker", "session_date"]).groupby("ticker", as_index=False).tail(limit)

    records = df.to_dict(orient="records") if not df.empty else []
    return {"count": len(records), "prices": records}


@app.get("/api/sentiment")
def get_sentiment(
    ticker: Optional[str] = Query(default=None),
    exchange: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    """Return latest engagement-weighted sentiment, direction, and technical S/R levels."""
    summary: List[Dict[str, Any]] = _read_json_if_exists(PROCESSED_DATA_DIR / "sentiment_summary.json", [])
    if ticker:
        summary = [row for row in summary if row.get("ticker") == ticker]
    if exchange:
        ex_upper = exchange.strip().upper()
        summary = [row for row in summary if str(row.get("exchange", "")).upper() == ex_upper]
    return {"count": len(summary), "sentiment": summary}


@app.get("/api/predictions")
def get_predictions(ticker: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    """Return latest next-session closing price predictions and walk-forward evaluations."""
    predictions: List[Dict[str, Any]] = _read_json_if_exists(PREDICTIONS_DATA_DIR / "latest_predictions.json", [])
    evaluations: List[Dict[str, Any]] = _read_json_if_exists(
        PREDICTIONS_DATA_DIR / "walk_forward_evaluations.json", []
    )
    reconciliations: List[Dict[str, Any]] = _read_json_if_exists(
        PREDICTIONS_DATA_DIR / "prediction_reconciliations.json", []
    )
    if ticker:
        predictions = [p for p in predictions if p.get("ticker") == ticker]
        evaluations = [e for e in evaluations if e.get("ticker") == ticker]
        reconciliations = [r for r in reconciliations if r.get("ticker") == ticker]

    # Annotate each prediction with its reconciliation outcome.
    recon_by_key = {
        (str(r.get("ticker")), str(r.get("as_of_session_date"))): r for r in reconciliations
    }
    enriched_predictions = []
    for p in predictions:
        rec = dict(p)
        match = recon_by_key.get((str(p.get("ticker")), str(p.get("as_of_session_date"))))
        if match:
            rec["reconciliation_status"] = "COMPLETED"
            rec["actual_session_date"] = match.get("actual_session_date")
            rec["actual_next_close"] = match.get("actual_next_close")
            rec["abs_error"] = match.get("abs_error")
            rec["pct_error"] = match.get("pct_error")
            rec["actual_direction"] = match.get("actual_direction")
            rec["direction_correct"] = match.get("direction_correct")
        else:
            rec["reconciliation_status"] = "PENDING"
        enriched_predictions.append(rec)

    return {
        "count": len(enriched_predictions),
        "predictions": enriched_predictions,
        "evaluations": evaluations,
        "reconciliations": reconciliations,
    }


@app.get("/api/reports")
def get_reports(exchange: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    """Return latest exchange-wise market intelligence report."""
    report: Dict[str, Any] = _read_json_if_exists(REPORTS_OUTPUT_DIR / "latest_report.json", {})
    if not report:
        return {"generated_at_utc": None, "exchanges": {}}
    if exchange:
        ex_upper = exchange.strip().upper()
        ex_data = report.get("exchanges", {}).get(ex_upper)
        if ex_data is None:
            raise HTTPException(status_code=404, detail=f"No report found for exchange: {exchange}")
        return {"generated_at_utc": report.get("generated_at_utc"), "exchanges": {ex_upper: ex_data}}
    return report


def _read_processed_csv(filename: str) -> List[Dict[str, Any]]:
    """Read a processed CSV artifact into a list of row dicts; [] when missing."""
    path = PROCESSED_DATA_DIR / filename
    if not path.exists():
        return []
    try:
        df = pd.read_csv(path)
        return df.to_dict(orient="records")
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed reading %s: %s", path, exc)
        return []


def _filter_records(
    records: List[Dict[str, Any]],
    ticker: Optional[str],
    exchange: Optional[str],
    limit: int,
) -> List[Dict[str, Any]]:
    if ticker:
        records = [r for r in records if str(r.get("ticker", "")) == ticker]
    if exchange:
        ex = exchange.strip().upper()
        records = [r for r in records if str(r.get("exchange", "")).upper() == ex]
    return records[: max(1, min(limit, 500))]


@app.get("/api/news")
def get_news(
    ticker: Optional[str] = Query(default=None),
    exchange: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> Dict[str, Any]:
    """Return scored Exa news articles (latest first) from processed artifacts."""
    records = _read_processed_csv("news_scored.csv") or _read_processed_csv("news_aligned.csv") or _read_processed_csv("news_cleaned.csv")
    records = _filter_records(records, ticker, exchange, limit)
    return {"count": len(records), "articles": records}


@app.get("/api/social")
def get_social_posts(
    ticker: Optional[str] = Query(default=None),
    exchange: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
) -> Dict[str, Any]:
    """Return scored social posts (latest first); empty until Apify quota allows scraping."""
    records = _read_processed_csv("social_scored.csv") or _read_processed_csv("social_aligned.csv")
    records = _filter_records(records, ticker, exchange, limit)
    return {"count": len(records), "posts": records}


@app.post("/api/pipeline/run")
def trigger_pipeline(payload: PipelineRunRequest = PipelineRunRequest()) -> Dict[str, Any]:
    """Run the full ingestion, sentiment, feature engineering, ML, and reporting pipeline."""
    try:
        return run_full_pipeline(
            days_back=payload.days_back,
            price_period=payload.price_period,
            run_finbert=payload.run_finbert,
            run_gemini=payload.run_gemini,
            run_evaluation=payload.run_evaluation,
            persist_db=payload.persist_db,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Pipeline execution failed: %s", exc)
        raise HTTPException(status_code=500, detail=f"Pipeline failed: {exc}") from exc
