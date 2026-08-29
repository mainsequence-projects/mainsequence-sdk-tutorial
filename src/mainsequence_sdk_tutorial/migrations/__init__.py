"""Migration provider for every MetaTable owned by the tutorial CodeRepository."""

from __future__ import annotations

from mainsequence.meta_tables.migrations import (
    build_alembic_version_metatable,
    build_metatable_migration_provider,
)

from mainsequence_sdk_tutorial.contracts import (
    ALEMBIC_VERSION_IDENTIFIER,
    ALEMBIC_VERSION_TABLE_NAME,
    METATABLE_NAMESPACE,
)
from mainsequence_sdk_tutorial.migrations.registry import metatable_provider_models
from mainsequence_sdk_tutorial.models import Base

TutorialAlembicVersion = build_alembic_version_metatable(
    class_name="TutorialAlembicVersion",
    namespace=METATABLE_NAMESPACE,
    identifier=ALEMBIC_VERSION_IDENTIFIER,
    schema="public",
    table_name=ALEMBIC_VERSION_TABLE_NAME,
)

migration = build_metatable_migration_provider(
    package="mainsequence_sdk_tutorial",
    migration_namespace=METATABLE_NAMESPACE,
    script_location="mainsequence_sdk_tutorial.migrations:",
    version_location_prefix="mainsequence_sdk_tutorial.migrations:versions",
    target_metadata=Base.metadata,
    alembic_registry=TutorialAlembicVersion,
    metatable_models=metatable_provider_models(),
)

__all__ = ["TutorialAlembicVersion", "migration"]
