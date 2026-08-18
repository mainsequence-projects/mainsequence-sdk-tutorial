from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def test_release_workflow_keeps_all_releases_automatic() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "1.2.0"
    resources = document["resources"]

    pipeline_jobs = [resource for resource in resources if resource["kind"] == "job"]
    assert len(pipeline_jobs) == 1
    pipeline_spec = pipeline_jobs[0]["spec"]
    assert pipeline_spec["execution_path"] == "scripts/market_pipeline_launcher.py"
    assert pipeline_spec["task_schedule"]["schedule"] == {
        "type": "crontab",
        "expression": "0 6 * * *",
    }
    assert "related_image_uid" not in pipeline_spec

    api_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] == "fastapi"
    ]
    assert len(api_releases) == 1
    assert api_releases[0]["spec"]["automatic_redeployment"]["enabled"] is True
    assert api_releases[0]["spec"]["automatic_redeployment"]["tag_regex"] is None
    assert api_releases[0]["spec"]["cors_allowed_origins"] == [
        "https://*.site-dev.main-sequence.app",
        "https://*.site.main-sequence.app",
    ]

    dashboard_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] == "streamlit_dashboard"
    ]
    assert len(dashboard_releases) <= 1
    if dashboard_releases:
        redeployment = dashboard_releases[0]["spec"]["automatic_redeployment"]
        assert redeployment["enabled"] is True
        assert redeployment["tag_regex"] is None

    for release in [*api_releases, *dashboard_releases]:
        assert "related_image_uid" not in release["spec"]


def test_workflow_declares_automatically_deployed_tutorial_agent() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    agent_resources = [
        resource
        for resource in document["resources"]
        if resource["kind"] == "project_coding_agent"
    ]

    if document["name"] == "mainsequence-sdk-tutorial-development":
        assert agent_resources == []
        return

    assert len(agent_resources) == 1
    agent_spec = agent_resources[0]["spec"]
    assert agent_spec["automatic_deployment"] is True
    assert agent_spec["automatic_redeployment_policy"]["tag_regex"] is None
