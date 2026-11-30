"""Asset registry, exchange metadata, and ticker alias definitions for HengSeng AI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class AssetConfig:
    """Configuration for a tracked financial asset."""

    ticker: str
    name: str
    exchange: str
    market: str
    timezone: str
    currency: str
    social_sources: tuple[str, ...]
    aliases: tuple[str, ...]
    market_open_local: str
    market_close_local: str


ASSETS: tuple[AssetConfig, ...] = (
    # Hong Kong (HKEX)
    AssetConfig(
        ticker="0700.HK",
        name="Tencent Holdings",
        exchange="HKEX",
        market="Hong Kong",
        timezone="Asia/Hong_Kong",
        currency="HKD",
        social_sources=("LIHKG", "Telegram"),
        aliases=("0700.HK", "0700", "700.HK", "Tencent", "Tencent Holdings", "騰訊", "腾讯"),
        market_open_local="09:30",
        market_close_local="16:00",
    ),
    AssetConfig(
        ticker="9988.HK",
        name="Alibaba Group",
        exchange="HKEX",
        market="Hong Kong",
        timezone="Asia/Hong_Kong",
        currency="HKD",
        social_sources=("LIHKG", "Telegram"),
        aliases=("9988.HK", "9988", "Alibaba", "Alibaba Group", "BABA", "阿里巴巴", "阿里"),
        market_open_local="09:30",
        market_close_local="16:00",
    ),
    AssetConfig(
        ticker="0005.HK",
        name="HSBC Holdings",
        exchange="HKEX",
        market="Hong Kong",
        timezone="Asia/Hong_Kong",
        currency="HKD",
        social_sources=("LIHKG", "Telegram"),
        aliases=("0005.HK", "0005", "5.HK", "HSBC", "HSBC Holdings", "匯豐", "汇丰"),
        market_open_local="09:30",
        market_close_local="16:00",
    ),
    AssetConfig(
        ticker="1299.HK",
        name="AIA Group",
        exchange="HKEX",
        market="Hong Kong",
        timezone="Asia/Hong_Kong",
        currency="HKD",
        social_sources=("LIHKG", "Telegram"),
        aliases=("1299.HK", "1299", "AIA", "AIA Group", "友邦", "友邦保險"),
        market_open_local="09:30",
        market_close_local="16:00",
    ),
    AssetConfig(
        ticker="3690.HK",
        name="Meituan",
        exchange="HKEX",
        market="Hong Kong",
        timezone="Asia/Hong_Kong",
        currency="HKD",
        social_sources=("LIHKG", "Telegram"),
        aliases=("3690.HK", "3690", "Meituan", "美團", "美团"),
        market_open_local="09:30",
        market_close_local="16:00",
    ),
    # South Korea (KRX)
    AssetConfig(
        ticker="005930.KS",
        name="Samsung Electronics",
        exchange="KRX",
        market="South Korea",
        timezone="Asia/Seoul",
        currency="KRW",
        social_sources=("Telegram", "Naver Finance"),
        aliases=("005930.KS", "005930", "Samsung", "Samsung Electronics", "삼성전자", "삼성"),
        market_open_local="09:00",
        market_close_local="15:30",
    ),
    AssetConfig(
        ticker="000660.KS",
        name="SK Hynix",
        exchange="KRX",
        market="South Korea",
        timezone="Asia/Seoul",
        currency="KRW",
        social_sources=("Telegram", "Naver Finance"),
        aliases=("000660.KS", "000660", "SK Hynix", "Hynix", "SK하이닉스", "하이닉스"),
        market_open_local="09:00",
        market_close_local="15:30",
    ),
    AssetConfig(
        ticker="035420.KS",
        name="NAVER",
        exchange="KRX",
        market="South Korea",
        timezone="Asia/Seoul",
        currency="KRW",
        social_sources=("Telegram", "Naver Finance"),
        aliases=("035420.KS", "035420", "NAVER", "Naver", "네이버"),
        market_open_local="09:00",
        market_close_local="15:30",
    ),
    AssetConfig(
        ticker="035720.KS",
        name="Kakao",
        exchange="KRX",
        market="South Korea",
        timezone="Asia/Seoul",
        currency="KRW",
        social_sources=("Telegram", "Naver Finance"),
        aliases=("035720.KS", "035720", "Kakao", "카카오"),
        market_open_local="09:00",
        market_close_local="15:30",
    ),
    AssetConfig(
        ticker="005380.KS",
        name="Hyundai Motor",
        exchange="KRX",
        market="South Korea",
        timezone="Asia/Seoul",
        currency="KRW",
        social_sources=("Telegram", "Naver Finance"),
        aliases=("005380.KS", "005380", "Hyundai", "Hyundai Motor", "현대차", "현대자동차"),
        market_open_local="09:00",
        market_close_local="15:30",
    ),
)

ASSET_BY_TICKER: Dict[str, AssetConfig] = {asset.ticker: asset for asset in ASSETS}


def get_asset(ticker: str) -> Optional[AssetConfig]:
    """Return AssetConfig for a canonical ticker, or None if not tracked."""
    return ASSET_BY_TICKER.get(ticker)


def get_assets_by_exchange(exchange: str) -> List[AssetConfig]:
    """Return all tracked assets for a given exchange (e.g. 'HKEX' or 'KRX')."""
    normalized = exchange.strip().upper()
    return [asset for asset in ASSETS if asset.exchange.upper() == normalized]


def get_all_tickers() -> List[str]:
    """Return list of all tracked canonical tickers."""
    return [asset.ticker for asset in ASSETS]
