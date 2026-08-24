from __future__ import annotations

from dataclasses import replace

from mainsequence_sdk_tutorial.integration_testing.acceptance import acceptance_report
from mainsequence_sdk_tutorial.integration_testing.models import Component, ResourceKind
from mainsequence_sdk_tutorial.migrations import migration

from .helpers import inventory, resource


def _rebuilt_inventory(branch: str = "development"):
    api_job = resource(1, ResourceKind.JOB, Component.API)
    api_job = replace(
        api_job,
        metadata={
            "generated_for_release": True,
            "automatic_deployment": False,
            "commit": "a" * 40,
        },
    )
    api = resource(
        2,
        ResourceKind.RESOURCE_RELEASE,
        Component.API,
        depends_on=(api_job.uid,),
    )
    api = replace(
        api,
        metadata={
            "automatic_deployment": True,
            "automatic_redeployment_tag_regex": None,
            "cors_allowed_origins": [
                "https://*.site-dev.main-sequence.app",
                "https://*.site.main-sequence.app",
            ],
        },
    )
    pipeline = resource(3, ResourceKind.JOB, Component.PIPELINE)
    pipeline = replace(
        pipeline,
        metadata={
            "automatic_deployment": True,
            "automatic_redeployment_tag_regex": None,
            "commit": "a" * 40,
        },
    )
    agent = resource(4, ResourceKind.AGENT, Component.AGENT)
    agent = replace(agent, metadata={"automatic_deployment": True})
    image = resource(5, ResourceKind.PROJECT_IMAGE, Component.IMAGE)
    image = replace(image, metadata={"is_ready": True, "commit": "a" * 40})

    tables = []
    for index, model in enumerate(migration.metatable_models, start=20):
        table = resource(index, ResourceKind.META_TABLE, Component.DATA)
        tables.append(
            replace(
                table,
                metadata={
                    "identifier": str(model.__metatable_identifier__),
                    "migration_provider_key": migration.migration_provider_key,
                },
            )
        )
    registry = resource(99, ResourceKind.META_TABLE, Component.DATA)
    tables.append(
        replace(
            registry,
            metadata={
                "identifier": str(migration.alembic_registry.__metatable_identifier__),
                "migration_provider_key": migration.migration_provider_key,
            },
        )
    )

    resources = [api_job, api, pipeline, agent, image, *tables]
    if branch == "main":
        dashboard_job = resource(6, ResourceKind.JOB, Component.DASHBOARD)
        dashboard = resource(
            7,
            ResourceKind.RESOURCE_RELEASE,
            Component.DASHBOARD,
            depends_on=(dashboard_job.uid,),
        )
        dashboard = replace(
            dashboard,
            metadata={
                "automatic_deployment": True,
                "automatic_redeployment_tag_regex": None,
            },
        )
        resources.extend([dashboard_job, dashboard])
    return replace(inventory(tuple(resources)), repository_branch=branch)


def test_development_rebuilt_inventory_passes() -> None:
    report = acceptance_report(_rebuilt_inventory())

    assert report["status"] == "passed"
    assert all(check["passed"] for check in report["checks"])


def test_main_requires_exactly_one_dashboard() -> None:
    report = acceptance_report(replace(_rebuilt_inventory(), repository_branch="main"))

    assert report["status"] == "failed"
    assert next(check for check in report["checks"] if check["id"] == "exact-dashboard-release")[
        "passed"
    ] is False


def test_main_rebuilt_inventory_passes_with_dashboard() -> None:
    assert acceptance_report(_rebuilt_inventory("main"))["status"] == "passed"


def test_acceptance_detects_wrong_commit_and_cors() -> None:
    current = _rebuilt_inventory()
    changed = []
    for item in current.resources:
        if item.component is Component.PIPELINE:
            item = replace(item, metadata={**item.metadata, "commit": "b" * 40})
        if item.kind is ResourceKind.RESOURCE_RELEASE and item.component is Component.API:
            item = replace(item, metadata={**item.metadata, "cors_allowed_origins": []})
        changed.append(item)
    report = acceptance_report(replace(current, resources=tuple(changed)))
    failed = {check["id"] for check in report["checks"] if not check["passed"]}

    assert {"pipeline-exact-commit", "fastapi-cors"} <= failed


def test_acceptance_rejects_noncanonical_or_dirty_context() -> None:
    current = replace(_rebuilt_inventory(), project_uid="wrong", git_dirty=True)
    report = acceptance_report(current)

    assert report["status"] == "failed"
    assert next(check for check in report["checks"] if check["id"] == "canonical-project-context")[
        "passed"
    ] is False
