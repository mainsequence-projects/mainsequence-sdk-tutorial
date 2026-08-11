"""SQLAlchemy contracts registered by the tutorial migration provider."""

from __future__ import annotations

import datetime
import uuid

from mainsequence.meta_tables import (
    PlatformManagedMetaTable,
    PlatformTimeIndexMetaTable,
    sqlalchemy_naming_convention,
)
from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Index, MetaData, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .contracts import (
    ASSET_TABLE_IDENTIFIER,
    ASSET_TABLE_NAME,
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_BAR_TABLE_NAME,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_NAME,
    LEGACY_DAILY_PRICE_TABLE_IDENTIFIER,
    LEGACY_DAILY_PRICE_TABLE_NAME,
    METATABLE_NAMESPACE,
)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=sqlalchemy_naming_convention())


class Asset(PlatformManagedMetaTable, Base):
    """Small instrument master shared by both time-indexed datasets."""

    __tablename__ = ASSET_TABLE_NAME
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = ASSET_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Instrument master for the real, public ETF symbols used by the tutorial market pipeline."
    )
    __metatable_labels__ = ["tutorial", "market-data", "instrument", "beginner"]

    uid: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        info={
            "label": "Instrument UID",
            "description": "Stable UUID for one tutorial market instrument.",
        },
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        info={
            "label": "Market Symbol",
            "description": "Public ticker symbol reused by the bar and metric tables.",
        },
    )
    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        info={
            "label": "Display Name",
            "description": "Beginner-friendly instrument name shown by consumers.",
        },
    )


class DailyPriceStorage(PlatformTimeIndexMetaTable, Base):
    """Frozen storage contract created by migration 0001.

    The enhanced tutorial does not write this table. The class remains because an
    applied Alembic revision is immutable migration history.
    """

    __tablename__ = LEGACY_DAILY_PRICE_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = LEGACY_DAILY_PRICE_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Legacy close-only tutorial table retained for migration history; use daily_market_bar."
    )
    __metatable_labels__ = ["tutorial", "legacy"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]

    time_index: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
    )
    close: Mapped[float] = mapped_column(Float, nullable=False)


class DailyMarketBarStorage(PlatformTimeIndexMetaTable, Base):
    """Daily OHLCV observations downloaded from the documented public source."""

    __tablename__ = DAILY_MARKET_BAR_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = DAILY_MARKET_BAR_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Completed daily OHLCV market bars from Yahoo Finance, keyed by UTC day and ETF symbol."
    )
    __metatable_labels__ = ["tutorial", "market-data", "ohlcv", "beginner"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]
    __cadence__ = "1d"

    time_index: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        info={"label": "Trading Day", "description": "Completed trading day in UTC."},
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
        info={"label": "Symbol", "description": "Ticker from the instrument master."},
    )
    open: Mapped[float] = mapped_column(
        Float, nullable=False, info={"description": "Unadjusted opening price in USD."}
    )
    high: Mapped[float] = mapped_column(
        Float, nullable=False, info={"description": "Unadjusted high price in USD."}
    )
    low: Mapped[float] = mapped_column(
        Float, nullable=False, info={"description": "Unadjusted low price in USD."}
    )
    close: Mapped[float] = mapped_column(
        Float, nullable=False, info={"description": "Unadjusted closing price in USD."}
    )
    adjusted_close: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"description": "Closing price adjusted for distributions and splits."},
    )
    volume: Mapped[int] = mapped_column(
        BigInteger, nullable=False, info={"description": "Units traded during the session."}
    )


class DailyMarketMetricStorage(PlatformTimeIndexMetaTable, Base):
    """Measured returns and realized volatility derived from adjusted closes."""

    __tablename__ = DAILY_MARKET_METRIC_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = DAILY_MARKET_METRIC_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Daily return, 20-session total return, and annualized 20-session realized volatility "
        "derived from the tutorial market-bar table."
    )
    __metatable_labels__ = ["tutorial", "market-data", "derived-metric", "beginner"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]
    __cadence__ = "1d"

    time_index: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, info={"description": "Measurement day in UTC."}
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
        info={"label": "Symbol", "description": "Ticker from the instrument master."},
    )
    daily_return: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"description": "One-session adjusted-close percentage change as a decimal."},
    )
    return_20d: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"description": "Adjusted-close return over the previous 20 trading sessions."},
    )
    realized_volatility_20d: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "description": (
                "Sample standard deviation of 20 daily returns, annualized with sqrt(252)."
            )
        },
    )
