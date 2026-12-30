from pathlib import Path

import yaml

from mainsequence_sdk_tutorial.contracts import (
    ARTIFACT_CHECK_JOB_ENTRYPOINT,
    ARTIFACT_CHECK_JOB_NAME,
    JOB_ENTRYPOINT,
    JOB_NAME,
    MIGRATION_JOB_ENTRYPOINT,
    MIGRATION_JOB_NAME,
    TUTORIAL_MCP_RESOURCE_KEY,
)

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")
EVERY_PUSH = {"enabled": True, "tag_regex": None}


def _resources_by_key(document: dict) -> dict[str, dict]:
    return {resource["key"]: resource for resource in document["resources"]}


def test_release_workflow_keeps_all_releases_automatic() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "3.0.0"
    resources = document["resources"]
    # The backend binds Jobs and releases by workflow path plus key: never rename one. The API's
    # one approved rename gave it tutorial_api, a key that can serve as the Helper's MCP prefix.
    assert TUTORIAL_MCP_RESOURCE_KEY == "tutorial_api"
    assert set(_resources_by_key(document)) == {
        "tutorial-market-pipeline-job",
        "tutorial-migration-job",
        "tutorial-artifact-check-job",
        "tutorial_api",
        "tutorial-harness-agent",
        "tutorial-market-briefing-agent",
    }

    jobs = [resource for resource in resources if resource["kind"] == "job"]
    assert len(jobs) == 3
    pipeline_spec = _resources_by_key(document)["tutorial-market-pipeline-job"]["spec"]
    assert pipeline_spec["name"] == JOB_NAME
    assert pipeline_spec["execution_path"] == JOB_ENTRYPOINT == "scripts/market_pipeline_launcher.py"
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
    # One connection may last the cluster's 600-second maximum, longer than the random walk's
    # five-minute stream; the 300-second default would cut that stream at its last point.
    assert api_releases[0]["spec"]["timeout_seconds"] == 600
    assert api_releases[0]["spec"]["cors_allowed_origins"] == [
        "https://*.site-dev.main-sequence.app",
        "https://*.site.main-sequence.app",
        "https://*.site-dev-t-73bcdc5a.main-sequence.app",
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
    by_key = _resources_by_key(document)
    # The Artifact check reads nothing of the branch and owns what it creates: it declares no
    # access at all.
    assert "access" not in by_key["tutorial-artifact-check-job"]
    for resource in resources:
        assert forbidden_fields.isdisjoint(resource["spec"])
        assert "access" not in resource["spec"]
        if resource["key"] != "tutorial-artifact-check-job":
            assert resource["access"]["branch"] == "reader"
    for key in (
        "tutorial-market-pipeline-job",
        "tutorial-migration-job",
        "tutorial_api",
    ):
        assert by_key[key]["access"]["branches"] == [
            {"repository": "MetaTables", "policy": "reader"}
        ]
    # The smallest policies the code needs: the API lists the market Job and its runs and starts
    # a run (Job runner); the Helper only calls the API (Release user). Neither changes the other.
    assert by_key["tutorial_api"]["access"]["resources"] == [
        {"key": "tutorial-market-pipeline-job", "policy": "runner"}
    ]
    assert by_key["tutorial-harness-agent"]["access"] == {
        "branch": "reader",
        "resources": [{"key": "tutorial_api", "policy": "user"}],
    }
    for resource in resources:
        access = resource.get("access", {})
        for entry in (*access.get("branches", []), *access.get("resources", [])):
            assert "policy" in entry and "level" not in entry
    assert by_key["tutorial_api"]["spec"]["public_ingress"] == []
    for key in ("tutorial_api", "tutorial-harness-agent"):
        assert by_key[key]["spec"]["min_scale"] == 0


def test_workflow_declares_automatically_deployed_tutorial_harness_agent() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    harness_agents = [
        resource
        for resource in document["resources"]
        if resource["kind"] == "harness_agent"
    ]

    assert len(harness_agents) == 2
    assert harness_agents[0]["key"] == "tutorial-harness-agent"
    harness_spec = harness_agents[0]["spec"]
    assert harness_spec["source_path"] == "api/tau/main.py"
    # The Helper uses only the tutorial API's MCP tools, acting for the person it serves.
    assert harness_agents[0]["acts_for_requester"] is False
    assert harness_spec["mcp_applications"] == [{"resource": "tutorial_api"}]
    assert harness_spec["env_vars"] == [
        {"name": "TAU_EXCLUDE_BASE_TOOLS", "value": "true"},
        {"name": "TAU_EXCLUDE_MAINSEQUENCE_MCP", "value": "true"},
    ]
    assert "secrets" not in harness_agents[0]["access"]
    assert _resources_by_key(document)["tutorial_api"]["spec"]["mcp_enabled"] is True
    assert harness_spec["llm_provider"] == "openai-codex"
    assert harness_spec["llm_model"] == "gpt-5.6-luna"
    assert harness_spec["llm_thinking"] == "medium"
    assert harness_spec["automatic_deployment"] is True
    assert harness_spec["automatic_redeployment"] == {
        "enabled": True,
        "tag_regex": None,
    }
    assert harness_spec["revision_retention_count"] == 3


def test_migration_gates_market_steps_then_api_and_tutorial_helper() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    resources = _resources_by_key(document)

    migration = resources["tutorial-migration-job"]
    assert migration["kind"] == "job"
    assert migration["spec"]["name"] == MIGRATION_JOB_NAME
    assert migration["spec"]["execution_path"] == MIGRATION_JOB_ENTRYPOINT
    assert Path(MIGRATION_JOB_ENTRYPOINT).is_file()
    assert "task_schedule" not in migration["spec"]
    assert "scheduled_command_args" not in migration["spec"]

    assert document["execution"] == {
        "steps": {
            "image": {"prepare_image": "tutorial_api"},
            "migrate": {
                "run_job": "tutorial-migration-job",
                "image_from": "image",
                "needs": ["image"],
            },
            "market_image": {
                "prepare_image": "tutorial-market-pipeline-job",
                "needs": ["migrate"],
            },
            "populate_market": {
                "run_job": "tutorial-market-pipeline-job",
                "image_from": "market_image",
                "needs": ["market_image"],
            },
            "deploy_api": {
                "deploy": "tutorial_api",
                "image_from": "image",
                "needs": ["populate_market"],
            },
            "agent_image": {"prepare_image": "tutorial-harness-agent"},
            "briefing_image": {"prepare_image": "tutorial-market-briefing-agent"},
            "deploy_briefing": {
                "deploy": "tutorial-market-briefing-agent",
                "image_from": "briefing_image",
                "needs": ["deploy_api", "briefing_image"],
            },
            "deploy_agent": {
                "deploy": "tutorial-harness-agent",
                "image_from": "agent_image",
                "needs": ["deploy_api", "agent_image"],
            },
        }
    }

    gated = {
        step[operation]
        for step in document["execution"]["steps"].values()
        for operation in ("prepare_image", "run_job", "deploy")
        if operation in step
    }
    # The Artifact check is in no step: a push creates it, and no deployment waits for it or
    # fails with it.
    assert gated == set(resources) - {"tutorial-artifact-check-job"}
    check = resources["tutorial-artifact-check-job"]
    assert check["kind"] == "job"
    assert check["spec"]["name"] == ARTIFACT_CHECK_JOB_NAME
    assert check["spec"]["execution_path"] == ARTIFACT_CHECK_JOB_ENTRYPOINT
    assert Path(ARTIFACT_CHECK_JOB_ENTRYPOINT).is_file()
    assert "task_schedule" not in check["spec"]
    assert check["spec"]["automatic_redeployment"] == EVERY_PUSH
    # One connected group deploys only when every member's promotion policy admits the push.
    for key in gated:
        assert resources[key]["spec"]["automatic_redeployment"] == EVERY_PUSH
    # These are source guards, not proof of hosted build/promotion ordering.
    assert resources["tutorial-market-pipeline-job"]["spec"]["task_schedule"]["schedule"] == {
        "type": "crontab",
        "expression": "0 6 * * *",
        "timezone": "UTC",
    }
