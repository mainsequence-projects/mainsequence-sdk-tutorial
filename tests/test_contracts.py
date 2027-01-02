from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import ValidationError
from sqlalchemy import CheckConstraint

from mainsequence_sdk_tutorial.command_center_contracts import (
    CONTRACT_BUNDLE_ROOT,
    contract_manifest_entry,
    load_contract_manifest,
    resolve_contract_bundle_root,
    validate_contract,
)
from mainsequence_sdk_tutorial.contracts import (
    ASSET_TABLE_IDENTIFIER,
    ASSET_TABLE_NAME,
    COMMAND_CENTER_DISCOVERY_CONTRACT,
    COMMAND_CENTER_SDK_COMMIT,
    COMMAND_CENTER_TABULAR_FRAME_CONTRACT,
    DAILY_MARKET_BAR_TABLE_IDENTIFIER,
    DAILY_MARKET_METRIC_TABLE_IDENTIFIER,
    FASTAPI_ENTRYPOINT,
    JOB_ENTRYPOINT,
    METATABLE_NAMESPACE,
    MIGRATION_PROVIDER,
    USER_PROFILE_TABLE_IDENTIFIER,
    USER_PROFILE_TABLE_NAME,
    display_name,
)
from mainsequence_sdk_tutorial.migrations.registry import metatable_provider_models
from mainsequence_sdk_tutorial.models import (
    Asset,
    DailyMarketBarStorage,
    DailyMarketMetricStorage,
    DailyPriceStorage,
    TutorialUserProfile,
)

CODE_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


def test_canonical_model_identities_and_registry() -> None:
    assert ASSET_TABLE_NAME == "asset"
    assert ASSET_TABLE_IDENTIFIER == f"{METATABLE_NAMESPACE}__asset"
    assert Asset.__metatable_identifier__ == ASSET_TABLE_IDENTIFIER
    assert DailyMarketBarStorage.__metatable_identifier__ == DAILY_MARKET_BAR_TABLE_IDENTIFIER
    assert DailyMarketMetricStorage.__metatable_identifier__ == DAILY_MARKET_METRIC_TABLE_IDENTIFIER
    assert USER_PROFILE_TABLE_NAME == "user_profile"
    assert USER_PROFILE_TABLE_IDENTIFIER == f"{METATABLE_NAMESPACE}__user_profile"
    assert TutorialUserProfile.__metatable_identifier__ == USER_PROFILE_TABLE_IDENTIFIER
    assert metatable_provider_models() == [
        Asset,
        DailyPriceStorage,
        DailyMarketBarStorage,
        DailyMarketMetricStorage,
        TutorialUserProfile,
    ]
    assert MIGRATION_PROVIDER == "mainsequence_sdk_tutorial.migrations:migration"
    assert len(
        [
            constraint
            for constraint in TutorialUserProfile.__table__.constraints
            if isinstance(constraint, CheckConstraint)
        ]
    ) == 3


def test_schema_and_concepts_match_the_lesson() -> None:
    models = metatable_provider_models()
    assert {m.__table__.schema for m in models} == {METATABLE_NAMESPACE}
    assert {m.__table__.name: m.__metatable_concept_name__ for m in models} == {
        "asset": display_name("Tutorial ETF", "Tutorial ETF"),
        "daily_price": display_name("Tutorial Daily Price", "Tutorial Daily Price"),
        "daily_market_bar": display_name("Tutorial Daily Market Bar", "Tutorial Daily Market Bar"),
        "daily_market_metric": display_name("Tutorial Daily Market Measurement", "Tutorial Daily Market Measurement"),
        "user_profile": display_name("Tutorial User Profile", "Tutorial User Profile"),
    }
    for model in models:
        name = model.__table__.name
        assert model.sql_name(dialect="postgresql") == f"{METATABLE_NAMESPACE}.{name}"
        assert model.sql_name(dialect="sqlite") == f"{METATABLE_NAMESPACE}__{name}"


def test_time_series_index_and_foreign_key_contracts() -> None:
    for storage in (DailyMarketBarStorage, DailyMarketMetricStorage):
        assert storage.__time_index_name__ == "time_index"
        assert storage.__index_names__ == ["time_index", "asset_identifier"]
        foreign_key = next(iter(storage.__table__.foreign_keys))
        assert foreign_key.column is Asset.__table__.c.asset_identifier


def test_release_entrypoints_follow_platform_discovery_contract() -> None:
    assert FASTAPI_ENTRYPOINT == "api/tutorial_api/main.py"
    assert JOB_ENTRYPOINT == "scripts/market_pipeline_launcher.py"
    for path in (FASTAPI_ENTRYPOINT, JOB_ENTRYPOINT):
        assert (CODE_REPOSITORY_ROOT / path).is_file()


def test_tutorial_enables_automatic_fastapi_delivery() -> None:
    tutorial = (CODE_REPOSITORY_ROOT / "docs" / "index.md").read_text(encoding="utf-8")

    assert ".mainsequence/workflows/tutorial-releases.yaml" in tutorial
    assert "automatic_redeployment:" in tutorial
    assert "resources create_fastapi" not in tutorial


@pytest.mark.parametrize(
    "contract",
    [COMMAND_CENTER_DISCOVERY_CONTRACT, COMMAND_CENTER_TABULAR_FRAME_CONTRACT],
)
def test_pinned_command_center_valid_and_invalid_fixtures(contract: str) -> None:
    entry = contract_manifest_entry(contract)
    for fixture_path in entry["fixtures"]["valid"]:
        payload = json.loads((CONTRACT_BUNDLE_ROOT / fixture_path).read_text(encoding="utf-8"))
        validate_contract(payload, contract)
    for fixture_path in entry["fixtures"]["invalid"]:
        payload = json.loads((CONTRACT_BUNDLE_ROOT / fixture_path).read_text(encoding="utf-8"))
        with pytest.raises((ValidationError, ValueError)):
            validate_contract(payload, contract)


def test_command_center_bundle_pin_is_explicit() -> None:
    assert load_contract_manifest()["package"] == "@dev-mainsequence/command-center-sdk"
    pin = (CODE_REPOSITORY_ROOT / "contracts" / "command-center-sdk" / "PINNED_FROM.md").read_text()
    assert COMMAND_CENTER_SDK_COMMIT in pin


def test_contract_bundle_resolves_from_installed_wheel_data(tmp_path: Path) -> None:
    missing_source = tmp_path / "missing-source"
    installed_bundle = tmp_path / "installed-contracts"
    installed_bundle.mkdir()
    (installed_bundle / "manifest.json").write_text("{}", encoding="utf-8")

    assert resolve_contract_bundle_root(missing_source, installed_bundle) == installed_bundle
