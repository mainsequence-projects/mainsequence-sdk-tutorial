---
name: project-workflows
description: Create and validate backend-managed deployment declarations under .mainsequence/workflows. Use when a project should deploy or schedule Jobs and ResourceReleases from versioned repository files.
---

# Main Sequence Project Workflows

Project workflow files are repository-authored deployment configuration. The
backend owns parsing, validation, defaults, permissions, and application.
Clients must not implement a second parser or construct a separate interpreted
deployment payload.

## Procedure

1. Identify the exact `ProjectBranch` public UID.
2. GET `/api/v1/project-branches/{uid}/workflow-template/`.
3. Copy and edit the returned YAML using its advertised `api_version`.
4. POST the proposed `path` and `content` to
   `/api/v1/project-branches/{uid}/validate-workflow/`.
5. Fix every backend validation error before committing.
6. Save the file as a direct `.yaml` or `.yml` child of
   `.mainsequence/workflows/` and commit it.
7. Inspect the repository-event action result and any resulting deployment
   runs. A successful Git commit alone does not prove deployment succeeded.

Repository processing is branch-specific. The event repository, exact
`refs/heads/...` ref, matched ProjectBranch, and full pushed commit must agree.
Project-code images are admitted only after the backend proves that full commit
is reachable from the exact ProjectBranch ref and builds one normalized,
checksummed source archive. A provider build must consume that archive; it does
not clone the repository or choose a branch tip. Any Job or runtime release
declared by the workflow may attach only a digest-pinned verified image for the
same ProjectBranch and commit.

Always retrieve a fresh template when the backend's current or supported
versions differ from the document version.

## File Contract

- Every file is independent and requires `api_version`, `name`, and
  `resources`.
- Version `1.0.0` supports `job` and `resource_release` declarations.
- Each resource has a stable `key`, a supported `kind`, and a typed `spec`.
- `spec` fields follow the canonical backend create/update endpoint contract.
- The validation endpoint is read-only and uses the same validator as
  repository processing.
- Only direct `.yaml` and `.yml` children are processed; nested files and other
  extensions are ignored.

Do not maintain `scheduled_jobs.yaml`; it is not a supported input.

## Application Semantics

A valid file creates or updates only the resources it declares. Removing a
resource declaration or deleting a file does not delete an existing backend
resource. Use that resource's explicit delete operation when deletion is
intended. There is no prune or strict-delete mode.

Files are processed independently. An invalid file is not applied and does not
block another valid file. Git commit SHA, file path, and blob hash identify the
document version; repository-event action results record processing status.
A successful workflow parse or source commit is not build or deployment
success. Inspect the project-image provenance/build state and resulting
DeploymentRun independently.

## ResourceRelease Automatic Redeployment

Use the file-only `automatic_redeployment` block when future repository events
should redeploy a ResourceRelease:

```yaml
automatic_redeployment:
  enabled: true
  tag_regex: null
```

`enabled` maps to the canonical automatic-deployment switch. `tag_regex`
configures the automatic-redeployment target policy; `null` accepts every
commit while enabled. Omitting the block preserves the existing configuration.

Initial workflow application calls the canonical ResourceRelease service
directly. It does not dispatch `pod_manager.automatic_deployment`; later
repository-driven redeployments remain owned by the automatic-redeployment
policy.

## Stop Conditions

Stop and request direction when the target ProjectBranch is ambiguous, the
backend rejects the document version or resource kind, a requested field is
absent from the accepted template and canonical endpoint contract, or an apply
result is ambiguous. Do not work around validation by reproducing backend
defaults or deployment logic in the client.
