from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def test_release_workflow_keeps_all_releases_automatic() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "2.3.0"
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
        if resource["kind"] == "fastapi"
    ]
    assert len(api_releases) == 1
    assert api_releases[0]["spec"]["source_path"] == "api/tutorial_api/main.py"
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

    for release in api_releases:
        assert "related_image_uid" not in release["spec"]

    assert all(resource["kind"] != "resource_release" for resource in resources)
    forbidden_fields = {
        "uid",
        "resource_uid",
        "related_image_uid",
        "agent_uid",
        "resource_release_uid",
        "deployment_uid",
        "cluster_uid",
        "release_kind",
    }
    for resource in resources:
        assert forbidden_fields.isdisjoint(resource["spec"])


def test_workflow_declares_automatically_deployed_tutorial_harness_agent() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    harness_agents = [
        resource
        for resource in document["resources"]
        if resource["kind"] == "harness_agent"
    ]

    assert len(harness_agents) == 1
    assert harness_agents[0]["key"] == "tutorial-harness-agent"
    harness_spec = harness_agents[0]["spec"]
    assert harness_spec["source_path"] == "api/tau/main.py"
    assert harness_spec["llm_provider"] == "openai-codex"
    assert harness_spec["llm_model"] == "gpt-5.5"
    assert harness_spec["llm_thinking"] == "medium"
    assert harness_spec["automatic_deployment"] is True
    assert harness_spec["automatic_redeployment"] == {
        "enabled": True,
        "tag_regex": None,
    }
    assert harness_spec["revision_retention_count"] == 3
