"""Explicit registry of the CodeRepository-owned MetaTable model classes."""

from __future__ import annotations

from typing import Any

from mainsequence.meta_tables.migrations import build_metatable_model_registry

from mainsequence_sdk_tutorial.models import (
    Asset,
    Base,
    DailyMarketBarStorage,
    DailyMarketMetricStorage,
    DailyPriceStorage,
    TutorialUserProfile,
)


def _metatable_model_sources() -> list[type[Any]]:
    return [
        Asset,
        DailyPriceStorage,
        DailyMarketBarStorage,
        DailyMarketMetricStorage,
        TutorialUserProfile,
    ]


def metatable_provider_models() -> list[type[Any]]:
    return build_metatable_model_registry(_metatable_model_sources(), base=Base)


__all__ = ["metatable_provider_models"]
