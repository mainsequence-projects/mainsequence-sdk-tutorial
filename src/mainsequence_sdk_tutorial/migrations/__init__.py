"""Migration provider for every MetaTable owned by the tutorial CodeRepository."""

from __future__ import annotations

from metatables.migrations import (
    AlembicMetaTableMigration,
    build_alembic_version_metatable,
)

from mainsequence_sdk_tutorial.contracts import (
    ALEMBIC_VERSION_IDENTIFIER,
    ALEMBIC_VERSION_TABLE_NAME,
    METATABLE_NAMESPACE,
    MIGRATION_NAMESPACE,
)
from mainsequence_sdk_tutorial.migrations.registry import metatable_provider_models
from mainsequence_sdk_tutorial.models import Base

TutorialAlembicVersion = build_alembic_version_metatable(
    class_name="TutorialAlembicVersion",
    namespace=METATABLE_NAMESPACE,
    identifier=ALEMBIC_VERSION_IDENTIFIER,
    table_name=ALEMBIC_VERSION_TABLE_NAME,
)

migration = AlembicMetaTableMigration(
    package="mainsequence_sdk_tutorial",
    migration_namespace=MIGRATION_NAMESPACE,
    script_location="mainsequence_sdk_tutorial.migrations:",
    # All copies ship the same immutable Python revisions. Only their storage differs.
    version_locations=["mainsequence_sdk_tutorial.migrations:versions/mainsequence_sdk_tutorial"],
    target_metadata=Base.metadata,
    alembic_registry=TutorialAlembicVersion,
    metatable_models=metatable_provider_models(),
    # Every workload of this branch holds `editor` on the namespace its migration Job created.
    branch_access={METATABLE_NAMESPACE: "editor"},
)

__all__ = ["TutorialAlembicVersion", "migration"]
