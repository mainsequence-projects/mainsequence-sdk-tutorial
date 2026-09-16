---
name: code-repository-workflows
description: Create and validate backend-managed API 2.3.0 deployment declarations under .mainsequence/workflows for Jobs, ResourceReleases, Static Sites, and the one branch-owned Harness Agent.
---

# Main Sequence CodeRepository Workflows

Repository workflow files are repository-authored deployment intent. Django owns
parsing, validation, permissions, exact-commit resolution, image orchestration,
deployment, and reconciliation. Clients must not implement another parser or
construct a second interpreted deployment payload.

## Procedure

1. Identify the exact `CodeRepositoryBranch` public UID.
2. GET `/api/v1/code-repository-branches/{uid}/workflow-template/`.
3. Edit the returned YAML using its advertised `api_version`.
4. POST `path` and `content` to
   `/api/v1/code-repository-branches/{uid}/validate-workflow/`.
5. Fix every validation error before committing.
6. Save the file as a direct `.yaml` or `.yml` child of
   `.mainsequence/workflows/` and commit it.
7. Inspect the repository-event action and resulting DeploymentRuns. A Git
   commit alone does not prove that deployment succeeded.

Repository processing is branch-specific. The event repository, exact branch
ref, persisted CodeRepositoryBranch, and full pushed commit must agree. Image
builds consume one backend-materialized, checksummed archive for that commit;
providers do not select branch HEAD. Automatically managed targets receive only
the verified digest-pinned project image selected by the backend.

## File Contract

- Every file requires `api_version`, `name`, and `resources`.
- `2.3.0` is current. It accepts `job`, `resource_release`, and
  `harness_agent`.
- Older supported versions accept only their backend-advertised kinds. They do
  not accept `harness_agent`.
- Every resource requires a stable `key`, supported `kind`, and typed `spec`.
- Only direct `.yaml` and `.yml` children are processed.
- Validation is read-only and uses the same validator as event application.
- Unknown fields are errors. Do not use `scheduled_jobs.yaml`.

Target-owned non-secret `env_vars` use this shape:

```yaml
env_vars:
  - name: FEATURE_MODE
    value: conservative
```

Omission preserves existing values, an empty list clears them, and a present
list replaces them. Static sites use `build_environment` instead. Reserved
platform credential, runtime, deployment-control, and transport variables are
rejected.

## Harness Agent

Use exactly one `harness_agent` declaration when the branch's project should
run the workspace-installed `ms-tau-sdk` coding harness.

`harness_agent` is the single concept throughout the deployment contract:

- public workflow kind: `harness_agent`;
- persisted ResourceRelease kind: `harness_agent`;
- DeploymentRun target kind: `harness_agent`;
- runtime label and observability kind: `harness_agent`.

The user does not declare FastAPI. The runtime may reuse the shared ASGI/FastAPI
deployer internally, but that is not the product kind. The user also does not
supply an Agent identity. Django creates the `Agent`, derives its Organization
Environment from the branch, creates the `harness_agent` release, binds both,
and returns `agent_uid` and `resource_release_uid` as results.

Example:

```yaml
api_version: "2.3.0"
name: repository-runtime
resources:
  - key: repository-harness-agent
    kind: harness_agent
    spec:
      resource_uid: "00000000-0000-4000-8000-000000000000"
      automatic_deployment: true
      automatic_redeployment:
        enabled: true
        tag_regex: null
      revision_retention_count: 3
      cpu_request: "1"
      memory_request: 2Gi
      spot: false
      env_vars:
        - name: TAU_PROFILE
          value: default
```

Supported `harness_agent.spec` fields are:

- `resource_uid`;
- optional `related_image_uid` only for a non-automatic path;
- `automatic_deployment`;
- `automatic_redeployment`;
- `revision_retention_count`;
- `cpu_request`, `memory_request`, `gpu_request`, `gpu_type`, and `spot`; and
- `env_vars`.

Never put any of the following in that spec:

- `agent_uid`;
- `release_kind`;
- `harness`;
- `agent_type`;
- a branch UID;
- an SDK, executor, or Astro image; or
- provider/model selection as deployment identity.

A CodeRepositoryBranch owns at most one Harness Agent across all workflow
files. Two declarations are invalid even when their keys, resources, or files
differ. The backend enforces this during per-file validation, cross-file event
validation, branch locking, and the database one-to-one relationship.

Automatic deployment builds/selects the ordinary project image for the exact
event commit, creates an immutable ResourceReleaseRevision, and deploys it
through the standard DeploymentRun and Knative lifecycle. It never bootstraps
or overlays a separate coding-agent image.

## Jobs

A Job spec may identify an existing Job by `uid`, or declare its name,
description, execution path, schedule, command arguments, compute, timeout,
placement, and automatic-redeployment intent. Do not submit an image UID or
commit selector for a workflow-managed Job. Django resolves the exact project
image after policy eligibility.

`scheduled_command_args` is an argument vector, not a shell string:

```yaml
scheduled_command_args:
  - python
  - -m
  - project.jobs.refresh
```

`task_schedule` uses the backend-advertised crontab fields and an IANA timezone.
Validate it through Django rather than reproducing cron rules locally.

## Resource Releases

Use `resource_release` for ordinary API or Static Site products. The user must
declare the product discriminator for this generic kind.

FastAPI example:

```yaml
- key: orders-api
  kind: resource_release
  spec:
    release_kind: fastapi
    resource_uid: "00000000-0000-4000-8000-000000000002"
    automatic_deployment: true
    automatic_redeployment:
      enabled: true
      tag_regex: null
    revision_retention_count: 3
```

A single FastAPI application factory may expose both HTTP and WebSocket routes.
Do not create a second release or add a `websocket_enabled` field. Platform
transport, gateway, ticket, and timeout policy remains backend-owned.

Static Site example:

```yaml
- key: command-center
  kind: resource_release
  spec:
    release_kind: static_site
    name: Command Center
    root_directory: web
    framework: vite
    output_directory: dist
    routing_mode: spa
    automatic_deployment: true
    automatic_redeployment:
      enabled: true
      tag_regex: null
    revision_retention_count: 3
```

Static sites do not accept `env_vars` or a runtime image. Use the declared
`build_environment` contract. Navigation placement and repository-backed icon
mask fields are accepted only for the workflow versions advertised by the
fresh backend template.

The retired `agent`, `streamlit_dashboard`, and
`code_repository_coding_agent` discriminators are invalid and must not be
translated.

## Automatic Redeployment

`automatic_deployment` is the target's master switch.
`automatic_redeployment` controls later repository-event eligibility:

```yaml
automatic_redeployment:
  enabled: true
  tag_regex: "^v[0-9]+\\.[0-9]+\\.[0-9]+$"
```

Omit the nested policy to use the backend-generated branch-specific SemVer
rule. Use explicit `tag_regex: null` only when every synchronized commit should
be eligible. Matching uses exact short tag names and full-match semantics.
Manual deployment does not silently enable automatic deployment.

For an automatically managed Job, FastAPI release, or Harness Agent, omit
`related_image_uid`; the backend resolves the exact project image. A disabled
ordinary FastAPI release requires its explicitly selected verified project
image. Static sites have their own build path.

## Runtime Environment And Secrets

Workflow YAML can contain only non-secret target configuration. Never place API
keys, tokens, passwords, private keys, runtime credentials, registry grants, or
secret references in it. Use the platform-owned secret and credential flows.

Harness Agent local debugging runs directly from the project workspace, for
example `uv sync` followed by `uv run ms-tau`. If local code needs authenticated
platform access, request a short-lived development grant for the already-created
Harness Agent and branch. MCP never receives or persists the redeemed secret.

## Observation And Failure Handling

After application, inspect the workflow result and referenced DeploymentRun.
Pending image dependencies, queued/running provider work, candidate revisions,
readiness, and activation are separate durable states. Do not repeat create
calls after an ambiguous provider response; reconcile the existing run.

A failed desired revision does not displace a prior ready active revision.
Retained revisions keep their exact image dependencies until canonical
retention cleanup removes them.

When validation fails, report exact backend paths and error codes. Do not invent
a corrected branch, resource UID, image, Agent UID, or deployment kind.
