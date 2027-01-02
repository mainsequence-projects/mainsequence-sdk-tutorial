"""SQLAlchemy contracts registered by the tutorial migration provider."""

from __future__ import annotations

import datetime
import uuid

from metatables import (
    PlatformManagedMetaTable,
    PlatformTimeIndexMetaTable,
    sqlalchemy_naming_convention,
)
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    MetaData,
    String,
    Uuid,
    func,
)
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
    USER_PROFILE_TABLE_IDENTIFIER,
    USER_PROFILE_TABLE_NAME,
    display_name,
)


def concept_name(name: str) -> str:
    """Distinguish another learner's concepts when both copies share a catalog."""
    return display_name(name, name)


class Base(DeclarativeBase):
    __metatable_namespace__ = METATABLE_NAMESPACE
    metadata = MetaData(naming_convention=sqlalchemy_naming_convention())


class Asset(PlatformManagedMetaTable, Base):
    """Small instrument master shared by both time-indexed datasets."""

    __tablename__ = ASSET_TABLE_NAME
    __metatable_identifier__ = ASSET_TABLE_IDENTIFIER
    __metatable_description__ = (
        "One row per exchange-traded fund (ETF) in the tutorial's list of public US symbols."
    )
    __metatable_concept_name__ = concept_name("Tutorial ETF")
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
    __metatable_identifier__ = LEGACY_DAILY_PRICE_TABLE_IDENTIFIER
    __metatable_description__ = (
        "One closing price per ETF per trading day from the original lesson. No new prices arrive."
    )
    __metatable_concept_name__ = concept_name("Tutorial Daily Price")
    __metatable_labels__ = ["tutorial", "legacy"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]

    time_index: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        info={
            "label": "Trading Day",
            "description": "UTC day of the legacy close-price observation.",
        },
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{METATABLE_NAMESPACE}.{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
        info={
            "label": "Symbol",
            "description": "ETF whose closing price was recorded.",
        },
    )
    close: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "Close",
            "description": "Legacy unadjusted closing price in USD.",
        },
    )


class DailyMarketBarStorage(PlatformTimeIndexMetaTable, Base):
    """Daily OHLCV observations downloaded from the documented public source."""

    __tablename__ = DAILY_MARKET_BAR_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_identifier__ = DAILY_MARKET_BAR_TABLE_IDENTIFIER
    __metatable_description__ = (
        "One row per ETF per completed trading day. Prices and volume come from Yahoo Finance after the market closes."
    )
    __metatable_concept_name__ = concept_name("Tutorial Daily Market Bar")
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
        ForeignKey(f"{METATABLE_NAMESPACE}.{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
        info={"label": "Symbol", "description": "ETF whose trading prices and volume were observed."},
    )
    open: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"label": "Open", "description": "Unadjusted opening price in USD."},
    )
    high: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"label": "High", "description": "Unadjusted high price in USD."},
    )
    low: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"label": "Low", "description": "Unadjusted low price in USD."},
    )
    close: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={"label": "Close", "description": "Unadjusted closing price in USD."},
    )
    adjusted_close: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "Adjusted Close",
            "description": "Closing price in USD adjusted for distributions and splits.",
        },
    )
    volume: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        info={"label": "Volume", "description": "Units traded during the session."},
    )


class DailyMarketMetricStorage(PlatformTimeIndexMetaTable, Base):
    """Measured returns and realized volatility derived from adjusted closes."""

    __tablename__ = DAILY_MARKET_METRIC_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_identifier__ = DAILY_MARKET_METRIC_TABLE_IDENTIFIER
    __metatable_description__ = (
        "One row per ETF per trading day after 21 prices. Returns and annualized volatility are calculated from adjusted closing prices after each daily update."
    )
    __metatable_concept_name__ = concept_name("Tutorial Daily Market Measurement")
    __metatable_labels__ = ["tutorial", "market-data", "derived-metric", "beginner"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]
    __cadence__ = "1d"

    time_index: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        info={"label": "Measurement Day", "description": "Measurement day in UTC."},
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(f"{METATABLE_NAMESPACE}.{ASSET_TABLE_NAME}.asset_identifier", ondelete="RESTRICT"),
        nullable=False,
        info={"label": "Symbol", "description": "ETF whose returns and volatility were measured."},
    )
    daily_return: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "Daily Return",
            "description": "One-session adjusted-close percentage change as a decimal.",
        },
    )
    return_20d: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "20-Day Return",
            "description": "Return over the previous 20 trading sessions as a decimal; 0.01 means 1%.",
        },
    )
    realized_volatility_20d: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "20-Day Realized Volatility",
            "description": (
                "Annualized variation of the last 20 daily returns as a decimal; 0.20 means 20%."
            )
        },
    )


class TutorialUserProfile(PlatformManagedMetaTable, Base):
    """Application-owned preferences for one authenticated tutorial user."""

    __tablename__ = USER_PROFILE_TABLE_NAME
    __table_args__ = (
        CheckConstraint(
            "experience_level IN ('beginner', 'comfortable', 'advanced')",
            name="experience_level_allowed",
        ),
        CheckConstraint(
            "preferred_symbol IN ('SPY', 'QQQ', 'IWM')",
            name="preferred_symbol_allowed",
        ),
        CheckConstraint(
            "preferred_metric IN "
            "('daily_return', 'return_20d', 'realized_volatility_20d')",
            name="preferred_metric_allowed",
        ),
    )
    __metatable_identifier__ = USER_PROFILE_TABLE_IDENTIFIER
    __metatable_description__ = (
        "One row per signed-in user who saved a symbol, measurement and experience level in the tutorial app."
    )
    __metatable_concept_name__ = concept_name("Tutorial User Profile")
    __metatable_labels__ = ["tutorial", "application-profile", "personalization", "beginner"]

    user_uid: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        info={
            "label": "User UID",
            "description": (
                "Canonical public UUID of the authenticated human; the API derives it from "
                "request context and never accepts it from a preference update body."
            ),
        },
    )
    experience_level: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="beginner",
        info={
            "label": "Experience Level",
            "description": "Application preference controlling how much explanation the tutorial shows.",
        },
    )
    preferred_symbol: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default="SPY",
        info={
            "label": "Preferred Symbol",
            "description": "ETF symbol the tutorial application should present first for this user.",
        },
    )
    preferred_metric: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        server_default="realized_volatility_20d",
        info={
            "label": "Preferred Metric",
            "description": "Market measurement the tutorial application should emphasize for this user.",
        },
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        info={
            "label": "Updated At",
            "description": "UTC timestamp of the most recent preference change.",
        },
    )
