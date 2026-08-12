from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def test_release_workflow_keeps_api_automatic_and_dashboard_manual() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "1.1.0"
    resources = document["resources"]

    api_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] == "fastapi"
    ]
    assert len(api_releases) == 1
    assert api_releases[0]["spec"]["automatic_redeployment"]["enabled"] is True

    dashboard_releases = [
        resource
        for resource in resources
        if resource["kind"] == "resource_release"
        and resource["spec"]["release_kind"] == "streamlit_dashboard"
    ]
    assert len(dashboard_releases) <= 1
    if dashboard_releases:
        assert (
            dashboard_releases[0]["spec"]["automatic_redeployment"]["enabled"]
            is False
        )


def test_workflow_declares_automatically_deployed_tutorial_agent() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))
    agent_resources = [
        resource
        for resource in document["resources"]
        if resource["kind"] == "project_coding_agent"
    ]

    assert len(agent_resources) == 1
    agent_spec = agent_resources[0]["spec"]
    assert agent_spec["automatic_deployment"] is True
    assert agent_spec["automatic_redeployment_policy"]["tag_regex"] is None
