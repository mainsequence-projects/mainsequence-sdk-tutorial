"""Validate this checkout's workflow using the current backend contract; deploy nothing."""

import json
from pathlib import Path

from mainsequence.client.exceptions import raise_for_response
from mainsequence.client.models_foundry import CodeRepositoryBranch
from mainsequence.client.utils import make_request

from mainsequence_sdk_tutorial.repository_setup import WORKFLOW_PATH, check_repository, configure


def main() -> int:
    root = Path.cwd()
    context = check_repository()
    configure(root, context.repository_branch, write=False)
    base = f"{CodeRepositoryBranch.get_object_url()}/{context.code_repository_branch_uid}"
    session = CodeRepositoryBranch.build_session()
    template = make_request(
        s=session, loaders=CodeRepositoryBranch.LOADERS, r_type="GET",
        url=f"{base}/workflow-template/", payload={}, time_out=30,
    )
    raise_for_response(template)
    result = make_request(
        s=session, loaders=CodeRepositoryBranch.LOADERS, r_type="POST",
        url=f"{base}/validate-workflow/",
        payload={"json": {"path": WORKFLOW_PATH.as_posix(),
                          "content": (root / WORKFLOW_PATH).read_text()}},
        time_out=30,
    )
    raise_for_response(result)
    document = result.json()
    print(json.dumps({"branch": context.repository_branch,
                      "template_api_version": template.json().get("api_version"),
                      "validation": document}, indent=2))
    return 0 if document.get("valid") is True else 1


if __name__ == "__main__":
    raise SystemExit(main())
