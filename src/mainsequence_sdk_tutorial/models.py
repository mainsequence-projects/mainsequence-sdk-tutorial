"""SQLAlchemy contracts registered by the tutorial migration provider."""

from __future__ import annotations

import datetime
import uuid

from mainsequence.meta_tables import (
    PlatformManagedMetaTable,
    PlatformTimeIndexMetaTable,
    sqlalchemy_naming_convention,
)
from sqlalchemy import DateTime, Float, ForeignKey, Index, MetaData, String, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .contracts import (
    ASSET_TABLE_IDENTIFIER,
    ASSET_TABLE_NAME,
    DAILY_PRICE_TABLE_IDENTIFIER,
    DAILY_PRICE_TABLE_NAME,
    METATABLE_NAMESPACE,
)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=sqlalchemy_naming_convention())


class Asset(PlatformManagedMetaTable, Base):
    """The two stable entities whose prices appear throughout the tutorial."""

    __tablename__ = ASSET_TABLE_NAME
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = ASSET_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Tutorial asset master containing the two stable entities used by every checkpoint."
    )
    __metatable_labels__ = ["tutorial", "asset", "beginner"]

    uid: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        info={
            "label": "Asset UID",
            "description": "Stable UUID for one tutorial asset.",
        },
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        info={
            "label": "Asset Identifier",
            "description": "Human-readable identity reused by the price table.",
        },
    )
    display_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        info={
            "label": "Display Name",
            "description": "Beginner-friendly name shown in API and dashboard output.",
        },
    )


class DailyPriceStorage(PlatformTimeIndexMetaTable, Base):
    """Published daily close prices written by :class:`DailyPrice`."""

    __tablename__ = DAILY_PRICE_TABLE_NAME
    __table_args__ = (Index(None, "asset_identifier"),)
    __metatable_namespace__ = METATABLE_NAMESPACE
    __metatable_identifier__ = DAILY_PRICE_TABLE_IDENTIFIER
    __metatable_description__ = (
        "Deterministic daily close prices keyed by UTC day and tutorial asset identifier."
    )
    __metatable_labels__ = ["tutorial", "daily-price", "beginner"]
    __time_index_name__ = "time_index"
    __index_names__ = ["time_index", "asset_identifier"]

    time_index: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        info={
            "label": "Time Index",
            "description": "UTC date represented as a timezone-aware timestamp.",
        },
    )
    asset_identifier: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            f"{ASSET_TABLE_NAME}.asset_identifier",
            ondelete="RESTRICT",
        ),
        nullable=False,
        info={
            "label": "Asset Identifier",
            "description": "Stable identity matching one row in the Asset MetaTable.",
        },
    )
    close: Mapped[float] = mapped_column(
        Float,
        nullable=False,
        info={
            "label": "Close",
            "description": "Deterministic tutorial closing price for the UTC day.",
        },
    )
