from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".mainsequence/workflows/tutorial-releases.yaml")


def test_release_workflow_keeps_api_automatic_and_dashboard_manual() -> None:
    document = yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))

    assert document["api_version"] == "1.0.0"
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
