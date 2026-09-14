from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def test_release_workflow_keeps_all_releases_automatic() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "2.2.0"
    resources = document["resources"]

    pipeline_jobs = [resource for resource in resources if resource["kind"] == "job"]
    assert len(pipeline_jobs) == 1
    pipeline_spec = pipeline_jobs[0]["spec"]
    assert pipeline_spec["execution_path"] == "scripts/market_pipeline_launcher.py"
    assert pipeline_spec["task_schedule"]["schedule"] == {
        "type": "crontab",
        "expression": "0 6 * * *",
        "timezone": "UTC",
    }
    assert pipeline_spec["automatic_redeployment"] == {
        "enabled": True,
        "tag_regex": None,
    }
    assert "related_image_uid" not in pipeline_spec

    api_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] == "fastapi"
    ]
    assert len(api_releases) == 1
    assert api_releases[0]["spec"]["automatic_deployment"] is True
    assert api_releases[0]["spec"]["automatic_redeployment"]["enabled"] is True
    assert api_releases[0]["spec"]["automatic_redeployment"]["tag_regex"] is None
    assert api_releases[0]["spec"]["revision_retention_count"] == 3
    assert api_releases[0]["spec"]["cors_allowed_origins"] == [
        "https://*.site-dev.main-sequence.app",
        "https://*.site.main-sequence.app",
    ]
    for websocket_runtime_field in {
        "websocket_enabled",
        "websocket_ping_interval_seconds",
        "websocket_ping_timeout_seconds",
        "websocket_max_message_bytes",
        "websocket_per_message_deflate",
        "websocket_ticket_store",
    }:
        assert websocket_runtime_field not in api_releases[0]["spec"]

    non_fastapi_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] != "fastapi"
    ]
    assert non_fastapi_releases == []

    for release in api_releases:
        assert "related_image_uid" not in release["spec"]


def test_workflow_declares_automatically_deployed_tutorial_agent() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    agent_resources = [
        resource
        for resource in document["resources"]
        if resource["kind"] == "code_repository_coding_agent"
    ]

    assert len(agent_resources) == 1
    assert agent_resources[0]["key"] == "tutorial-code-repository-agent"
    agent_spec = agent_resources[0]["spec"]
    assert agent_spec["automatic_deployment"] is True
    assert agent_spec["automatic_redeployment_policy"]["tag_regex"] is None
    assert "code_repository_branch_uid" not in agent_spec
    assert "code_repository_image_uid" not in agent_spec
    assert "code_repository_executor_image_uid" not in agent_spec
