---
name: code-repository-to-agent
description: Prepare or review an existing Main Sequence CodeRepository as a truthful repository-backed Harness Agent by defining repository instructions, repository-owned skills, Tau project tools, and the repository source card, then deploy it through the harness_agent workflow.
---

# Main Sequence CodeRepository To Harness Agent

Use this skill to turn an existing Main Sequence CodeRepository into a
repository-backed Harness Agent. Start with `code-repository-design` to obtain
an accepted architecture and CodeRepository Blueprint when design work remains.

The calling agent inspects and edits the repository. MCP supplies platform
meaning and approved operations.

## Architecture

A Harness Agent executes verified repository behavior from the branch's normal
project image. The project installs and locks `ms-tau-sdk` as its SDK distribution,
imports the `ms_tau_sdk` Python package, and exposes the SDK application through
`api/tau/main.py`. Django creates the Agent identity and a `harness_agent`
ResourceRelease when it applies the repository workflow.

Each CodeRepositoryBranch owns at most one Harness Agent. The branch supplies
the source, dependency lock, `.tau` configuration, Tau API module, project
image, commit, Organization, and Organization Environment.

The backend derives runtime identity and deployment state. The workflow result
returns the created Agent UID and ResourceRelease UID. The project lock selects
the SDK version, and the Harness Agent release owns automatic redeployment
policy. The SDK supplies the ASGI application factory through
`ms_tau_sdk.create_app`.

## Add The Tau API

Use Python 3.13 or newer. Add the SDK dependency from the repository root:

```bash
uv add ms-tau-sdk
```

Commit the resulting `pyproject.toml` and `uv.lock`. The project dependency
resolver selects the compatible SDK version and records the complete resolved
environment in the lockfile. Application code imports the `ms_tau_sdk` package.

Create the Tau API package:

```text
api/
├── __init__.py
└── tau/
    ├── __init__.py
    └── main.py
```

Use the SDK's application factory in `api/tau/main.py`:

```python
"""Repository Harness Agent ASGI entrypoint."""

from ms_tau_sdk import create_app

app = create_app()
```

This module is the repository's Harness Agent API entrypoint. It exposes the
SDK-owned health, readiness, version, chat, response, session, streaming, A2A,
authentication, persistence, and shutdown behavior from the project workspace.

Verify the installed package and import path:

```bash
uv sync --locked
uv run python -c "import ms_tau_sdk; from api.tau.main import app; print(type(app).__name__)"
```

## Local Development

Local development uses Tau's authenticated local mode. First use the project's
normal Main Sequence login or environment-export workflow to obtain the user
access and refresh JWTs for the intended backend. Then, from the repository
root, configure the exact provider and model and start Tau:

```bash
export MAINSEQUENCE_AUTH_MODE=jwt
export MAINSEQUENCE_ACCESS_TOKEN="<exported-user-access-token>"
export MAINSEQUENCE_REFRESH_TOKEN="<exported-user-refresh-token>"
export TAU_LOCAL_MODE=true
export TAU_LOCAL_PROVIDER="<provider>"
export TAU_LOCAL_MODEL="<model>"
# Optional:
export TAU_LOCAL_THINKING="<thinking-level>"

uv run ms-tau
```

Set `MAINSEQUENCE_BACKEND` when the intended platform is different from Tau's
default backend. `TAU_LOCAL_PROVIDER` and `TAU_LOCAL_MODEL` are required,
non-secret execution selections; `TAU_LOCAL_THINKING` is optional. The JWT pair
authenticates provider hydration and the live Main Sequence MCP connection.

The Tau integration adds the `ms-tau-sdk` distribution and imports the
`ms_tau_sdk` package. Authentication uses the JWT environment and public HTTP
refresh contract directly; the `mainsequence` Python distribution remains
outside Tau's dependency and import graph.

## Repository Artifacts

Prepare this repository-owned structure:

```text
AGENTS.md
pyproject.toml
uv.lock
api/
└── tau/
    ├── __init__.py
    └── main.py
.agents/
├── agent_card.json
└── skills/
    └── <repository-skill>/
        └── SKILL.md
.tau/
└── extensions/
    └── <tool-package>/
        ├── extension.py
        └── <tool-helper>.py
```

The managed `.agents/skills/mainsequence/` tree supplies platform and SDK
guidance. Repository capability declarations come from the repository-owned
skill directories. Tau project tools load from `.tau/extensions` and provide
structured executable operations for repository skills.

## Procedure

1. Inspect the repository purpose, Python version, dependency manager,
   application packages, CLI, Tau extensions, tests, and agent artifacts.
2. Add and lock `ms-tau-sdk` in the project dependency manifest.
3. Create `api/tau/main.py`, import `create_app` from `ms_tau_sdk`, and assign
   the created application to the module-level `app` symbol.
4. Verify the SDK import, Tau API import, health endpoint, and readiness
   endpoint from the repository workspace.
5. Define the Harness Agent's role, supported work, inputs, outputs, side
   effects, safety conditions, and observable success criteria.
6. Map every capability to executable repository behavior, documentation, and
   focused validation.
7. Create or update the exact `## CodeRepository-Specific Instructions`
   section in `AGENTS.md`.
8. Create or update focused repository-owned skills under `.agents/skills/`.
9. Create or update Tau extension adapters under `.tau/extensions/` for
   structured project tools in the accepted design.
10. Create or update `.agents/agent_card.json` from the verified repository
   behavior.
11. Validate instructions, skills, tools, source-card entries, paths, inputs,
   outputs, and side effects as one coherent contract.
12. Synchronize the branch so Django indexes `api/tau/main.py` as a FastAPI
    `CodeRepositoryResource` and obtain that resource's UID.
13. For deployment work, use `code-repository-workflows` to add one `kind: harness_agent` declaration
    for the branch and validate it through Django.
14. Commit the repository changes, synchronize the branch, and observe the
    resulting DeploymentRun.
15. Use `log-exploration` for the exact Agent, ResourceRelease, or DeploymentRun
    when runtime diagnosis is required.

For planning requests, return this procedure adapted to the repository and
identify the files each step will produce.

## Repository Instructions

The `## CodeRepository-Specific Instructions` section records:

- repository purpose and operating boundary;
- work the Harness Agent performs;
- escalation conditions and responsible owner;
- repository-owned skills used for specialized work;
- repository-specific validation commands;
- mutation and approval requirements; and
- safety rules tied to actual repository behavior.

Write these instructions specifically for the repository. Reference managed
Main Sequence guidance by skill name and keep repository details in this
section.

## Repository-Owned Skills

Create one narrow skill for each coherent user workflow. Each skill records:

- a precise trigger;
- required inputs and produced outputs;
- the executable CLI commands or Tau tools it uses;
- preconditions and authorization requirements;
- observable side effects;
- validation commands;
- completion criteria; and
- escalation conditions.

Ground each claim in implemented repository behavior. When a required behavior
still needs implementation, record that implementation gap and obtain the
appropriate authorization before adding it.

## Tau Project Tools

Register structured project tools under
`.tau/extensions/<tool-package>/extension.py`. Match tool names and schemas to
the workflows documented by repository-owned skills.

Keep reusable business logic in the application package. Tau adapters call
that logic and translate structured tool inputs and outputs. Tools execute with
the Harness Agent's runtime identity, session, filesystem, environment, and
platform permissions.

Use canonical SDK, MCP, and DRF operations for live platform state. The
backend-derived Organization Environment remains the authorization scope for
the deployed Harness Agent.

## Repository Source Card

Create `.agents/agent_card.json` as the repository-authored source definition.
It contains stable identity, description, version, response-kind profile, and
repository-owned skill descriptions.

```json
{
  "name": "Portfolio Risk Analyst",
  "description": "Reviews portfolio risk using verified repository behavior.",
  "version": "1.0.0",
  "capabilities": {
    "extensions": [
      {
        "uri": "https://mainsequence.ai/a2a/extensions/response-kind/v1",
        "description": "Select a completed message or asynchronous task response.",
        "required": false,
        "params": {
          "supportedResponseKinds": ["message", "task"],
          "defaultResponseKind": "message"
        }
      }
    ]
  },
  "skills": [
    {
      "id": "portfolio-risk-review",
      "name": "Portfolio Risk Review",
      "description": "Review exposures and report material risks.",
      "tags": ["portfolio", "risk"],
      "examples": ["Review the current portfolio risk concentrations."],
      "path": ".agents/skills/portfolio-risk-review/SKILL.md"
    }
  ]
}
```

Use meaningful human-facing names, stable kebab-case skill IDs, factual tags,
and repository-relative paths to existing skill files. Describe response kinds
implemented by the runtime and backend. Use `message` as the standard response
kind and add `task` when asynchronous task behavior is implemented.

At deployment, the Harness Agent runtime materializes the complete A2A card
with concrete URLs, protocol bindings, enforced security, transport and media
capabilities, and the supported response-kind intersection.

## Harness Agent Workflow

Use the backend-provided workflow template as the source for the current field
shape. The deployment intent has this structure:

```yaml
- key: repository-harness-agent
  kind: harness_agent
  spec:
    resource_uid: "00000000-0000-4000-8000-000000000000"
    automatic_deployment: true
    automatic_redeployment:
      enabled: true
      tag_regex: null
    revision_retention_count: 3
    env_vars:
      - name: TAU_PROFILE
        value: default
```

Set `resource_uid` to the `CodeRepositoryResource.uid` indexed from
`api/tau/main.py`. That module imports `ms_tau_sdk.create_app` and exposes the
created ASGI application as `app`. Django resolves the resource and ordinary
project image at the exact repository event commit, creates the Agent identity,
creates the `harness_agent` release, and binds the two records.

Set `automatic_deployment` to enable repository-event deployment. Configure
`automatic_redeployment.enabled` and `tag_regex` as the release's update
policy. A null `tag_regex` accepts every synchronized commit while enabled; a
bounded regular expression full-matches accepted short tags.

Place plain runtime configuration values in `env_vars`. Store protected values
through the platform's Secret and Constant facilities.

## Validation

Complete these checks before reporting success:

1. Verify `pyproject.toml` declares `ms-tau-sdk` and `uv.lock` contains its
   resolved version.
2. Run `uv sync --locked` successfully from the project root.
3. Import `ms_tau_sdk.create_app` and `api.tau.main:app` successfully.
4. Verify the Tau dependency and import graph contains
   `ms-tau-sdk`/`ms_tau_sdk`, with the `mainsequence` Python distribution
   absent from that graph.
5. Start the Tau API in authenticated local mode with the required JWT,
   provider, and model variables; verify `/health`, `/ready`, and `/version`.
6. Parse `.agents/agent_card.json` as a JSON object.
7. Verify its name, description, version, capabilities, and skill entries.
8. Verify every skill ID is unique and every skill path resolves to a
   repository-owned Markdown file.
9. Verify every skill's commands and Tau tools exist and match their documented
   schemas.
10. Compare every capability claim with implementation, documentation, and
   focused tests.
11. Verify `AGENTS.md`, repository skills, Tau tools, and the source card describe
    the same behavior and safety boundaries.
12. Run the repository's focused validation commands.
13. Verify Django indexed `api/tau/main.py` and record its resource UID.
14. Validate the `harness_agent` workflow through Django for deployment work.
15. Inspect the workflow result for the backend-created Agent UID,
    ResourceRelease UID, and DeploymentRun UID.
16. Observe DeploymentRun completion and runtime availability independently
    from repository-source validation.

## Result

Report:

1. verified repository purpose and Harness Agent role;
2. repository-owned files created or changed;
3. executable behaviors connected to each skill;
4. validation commands and results;
5. remaining implementation gaps or escalation items; and
6. the `harness_agent` workflow result and observed DeploymentRun when
   deployment was requested.
