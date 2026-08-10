from __future__ import annotations

from mainsequence_sdk_tutorial.contracts import (
    ASSET_TABLE_IDENTIFIER,
    ASSET_TABLE_NAME,
    DAILY_PRICE_TABLE_IDENTIFIER,
    DAILY_PRICE_TABLE_NAME,
    MIGRATION_PROVIDER,
)
from mainsequence_sdk_tutorial.migrations.registry import metatable_provider_models
from mainsequence_sdk_tutorial.models import Asset, DailyPriceStorage


def test_canonical_model_identities() -> None:
    assert ASSET_TABLE_IDENTIFIER == ASSET_TABLE_NAME
    assert DAILY_PRICE_TABLE_IDENTIFIER == DAILY_PRICE_TABLE_NAME
    assert Asset.__metatable_identifier__ == ASSET_TABLE_IDENTIFIER
    assert Asset.__tablename__ == ASSET_TABLE_NAME
    assert DailyPriceStorage.__metatable_identifier__ == DAILY_PRICE_TABLE_IDENTIFIER
    assert DailyPriceStorage.__tablename__ == DAILY_PRICE_TABLE_NAME
    assert MIGRATION_PROVIDER == "mainsequence_sdk_tutorial.migrations:migration"


def test_migration_registry_contains_both_product_tables() -> None:
    assert metatable_provider_models() == [Asset, DailyPriceStorage]


def test_daily_price_index_contract() -> None:
    assert DailyPriceStorage.__time_index_name__ == "time_index"
    assert DailyPriceStorage.__index_names__ == ["time_index", "asset_identifier"]


def test_daily_price_foreign_key_resolves_in_provider_metadata() -> None:
    foreign_key = next(iter(DailyPriceStorage.__table__.foreign_keys))

    assert Asset.__table__.schema is None
    assert DailyPriceStorage.__table__.schema is None
    assert foreign_key.column is Asset.__table__.c.asset_identifier
