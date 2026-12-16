"""Phase 11b: SQLAlchemy ORM models for Assets, Social, News, Prices, Sentiment, Predictions, Evaluations."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from config.assets import ASSETS


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Asset(Base):
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(20), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    market: Mapped[str] = mapped_column(String(40), nullable=False)
    timezone: Mapped[str] = mapped_column(String(50), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)


class SocialPost(Base):
    __tablename__ = "social_posts"
    __table_args__ = (UniqueConstraint("post_id", "ticker", name="uq_social_post_ticker"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    market: Mapped[str] = mapped_column(String(40), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    timestamp_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    session_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    likes: Mapped[int] = mapped_column(Integer, default=0)
    reposts: Mapped[int] = mapped_column(Integer, default=0)
    views: Mapped[int] = mapped_column(Integer, default=0)
    author_followers: Mapped[int] = mapped_column(Integer, default=0)
    author: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class FinancialNews(Base):
    __tablename__ = "financial_news"
    __table_args__ = (UniqueConstraint("article_id", "ticker", name="uq_news_article_ticker"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    article_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    headline: Mapped[str] = mapped_column(Text, nullable=False)
    highlights: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    published_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    session_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)


class PriceHistory(Base):
    __tablename__ = "price_history"
    __table_args__ = (UniqueConstraint("ticker", "session_date", name="uq_price_ticker_session"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    exchange: Mapped[str] = mapped_column(String(20), nullable=False)
    session_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    market_close_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    open: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    high: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    low: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    close: Mapped[float] = mapped_column(Float, nullable=False)
    volume: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class SentimentResult(Base):
    __tablename__ = "sentiment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    session_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    mentions: Mapped[int] = mapped_column(Integer, default=0)
    weighted_sentiment: Mapped[float] = mapped_column(Float, default=0.0)
    news_sentiment: Mapped[float] = mapped_column(Float, default=0.0)
    positive_ratio: Mapped[float] = mapped_column(Float, default=0.0)
    negative_ratio: Mapped[float] = mapped_column(Float, default=0.0)
    direction: Mapped[str] = mapped_column(String(20), default="sideways")
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    as_of_session_date: Mapped[str] = mapped_column(String(20), nullable=False)
    last_close: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_next_close: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_change_pct: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_direction: Mapped[str] = mapped_column(String(20), nullable=False)
    model_variant: Mapped[str] = mapped_column(String(30), nullable=False)
    generated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticker: Mapped[str] = mapped_column(String(20), ForeignKey("assets.ticker"), nullable=False, index=True)
    variant: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    n_observations: Mapped[int] = mapped_column(Integer, default=0)
    n_predictions: Mapped[int] = mapped_column(Integer, default=0)
    mae: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rmse: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mape: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    directional_accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    beats_baseline_mae: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    evaluated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


def seed_assets(session) -> None:
    """Upsert the 10 tracked HKEX and KRX assets into PostgreSQL."""
    existing = {row.ticker for row in session.query(Asset.ticker).all()}
    for cfg in ASSETS:
        if cfg.ticker not in existing:
            session.add(
                Asset(
                    ticker=cfg.ticker,
                    name=cfg.name,
                    exchange=cfg.exchange,
                    market=cfg.market,
                    timezone=cfg.timezone,
                    currency=cfg.currency,
                )
            )
    session.commit()
