---
name: resource-release
description: Create, configure, deploy, and inspect Main Sequence ResourceReleases through the canonical MCP operations. Use for runtime or static release discovery, source and image selection, automatic redeployment configuration, explicit deployment, and DeploymentRun observation.
---

# Main Sequence Resource Release

Use this skill for the shared ResourceRelease lifecycle. Main Sequence MCP
projects the canonical DRF operations; it does not implement another release,
deployment, permission, or retry system.

Read `mainsequence://platform/ontology` before operating on ProjectBranch,
ResourceRelease, Image, or DeploymentRun identities. Read the separate
`mainsequence://platform/skills/static-site` skill when the target release kind
is `static_site`.

## Preserve Canonical Ownership

Pod Manager owns release persistence, validation, authorization, image and
source resolution, automatic promotion, deployment orchestration, and run
state. MCP owns only protocol adaptation and this operation guidance.

The public release kinds are:

- `streamlit_dashboard`;
- `agent`, meaning a runtime ResourceRelease and not a Project Coding Agent;
- `fastapi`; and
- `static_site`.

Every ResourceRelease belongs to one exact ProjectBranch. Use the public
ProjectBranch UID for branch-scoped discovery and never substitute a logical
Project UID.

## Discover Existing Releases

Use `resource_release.list` with bounded `limit` and `offset`. Prefer exact
filters such as `project_branch_uid`, `release_kind`, or `uid` before free-text
search. The response is the canonical paginated collection with `count`,
`next`, `previous`, `results`, `controls`, and `actions`.

Use `resource_release.get` with `resource_release_uid` before configuration or
deployment. Detail is discriminated by `release_kind`; do not assume runtime
fields exist on a static site or static configuration exists on a runtime
release.

Collection `actions` describe authenticated DRF collection actions for user
interfaces. They do not create unregistered MCP tools. Never invoke an action's
raw endpoint through a generic HTTP or API proxy.

## Prepare Runtime Release Inputs

Runtime release creation requires two public references from the same intended
ProjectBranch and code revision:

1. Resolve an indexed source with `project_resource.list`. Use
   `ProjectResource.uid` as `resource_uid`. This operation does not scan or
   synchronize the repository and does not return stored code.
2. Resolve an execution image with `project_image.list` or
   `project_image.get`. Use `ProjectImage.uid` as `related_image_uid`.
3. If the required image does not exist, call `project_image.create` once and
   inspect the returned image with `project_image.get` until its canonical
   state establishes whether it is ready or failed.
4. Verify the source kind, image ProjectBranch, frozen commit, digest-pinned
   output, and read-only verified source provenance are compatible with the
   intended `streamlit_dashboard`, `agent`, or `fastapi` release.

The backend admits project source only after proving that the full commit is
reachable from the exact ProjectBranch ref, then supplies every provider one
normalized checksummed archive. Do not accept an image whose provenance is
missing or unverified, infer provenance from its tag, or treat a matching
commit alone as sufficient when the image belongs to another ProjectBranch.

Do not use numeric resource or image identifiers. Do not retry an ambiguous
image creation or release creation automatically.

## Prepare Static-Site Inputs

For `static_site`, read the separate static-site skill and call
`resource_release.static_site_capabilities` for the exact ProjectBranch before
creation or static configuration changes. That live DRF response owns supported
fields, defaults, choices, conditions, and constraints. The installed Command
Center SDK skills own frontend implementation.

## Configure Automatic Redeployment

`automatic_deployment` is the master switch for repository-triggered
redeployment. The only promotion rule is the nested target-owned policy:

```json
{
  "automatic_deployment": true,
  "automatic_redeployment_policy": {
    "tag_regex": null
  }
}
```

- Omit `automatic_redeployment_policy` during creation to persist stable SemVer
  on `main` or branch-qualified SemVer on another branch.
- Send `{"tag_regex": null}` to allow every synchronized commit when the
  master switch is enabled.
- Send a bounded non-empty regex to require a full match against a valid short
  Git tag pointing to the exact synchronized commit.
- Never send `policy_revision`; it is read-only.
- Never send a flat `tag_regex`, `trigger_mode`, `rule_type`, or a client-side
  Git evaluation result.

Explicit manual deployment is independent of this promotion rule and does not
change it.

## Create A Release

Call `resource_release.create` once with the exact discriminated request:

- runtime kinds use `resource_uid` and `related_image_uid`; or
- `static_site` uses `project_branch_uid`, `name`, and only currently
  advertised static configuration.

Creation uses the canonical authorization, credit, validation, persistence,
and asynchronous initial-deployment behavior. A successful create response
identifies the release; it is not proof that the first deployment is active.

## Update Configuration

Call `resource_release.update` with `resource_release_uid` and only fields that
belong to that release kind.

Runtime releases accept only:

- `automatic_deployment`; and
- `automatic_redeployment_policy`.

Static sites additionally accept the canonical static configuration fields
advertised by `resource_release.static_site_capabilities`, including the
complete write-only `build_environment` map.

An update replaces the submitted configuration values and returns the canonical
release detail. It does not deploy the release. Re-read the release after an
ambiguous result before deciding whether another update is necessary.

Browser build-environment values are not secret storage. Never place a token,
credential, private key, or secret value in `build_environment`. Submitted
values are write-only and responses expose only their keys.

## Deploy The Current Version

When explicit deployment is requested, call
`resource_release.deploy_current_version` with only
`resource_release_uid`. The operation deploys the ProjectBranch's persisted
current commit; it does not accept an arbitrary commit, tag, policy override,
or MCP idempotency key.

The operation requires canonical edit access, may perform build or provider
work, is non-idempotent, and returns the unified DeploymentRun projection. Do
not automatically retry an ambiguous response.

A runtime ResourceRelease receives a backend-derived public ProjectBranch
context during runtime-credential exchange. The deployed SDK uses that
authenticated context for branch-owned operations without requiring a Git
checkout. The container cannot select another ProjectBranch or Organization
Environment through branch text, environment values, request data, or image
metadata.

## Observe Deployment State

Use `deployment_run.get` for the returned run UID. Use
`deployment_run.list` for bounded history, normally filtering by
`target_uid=resource_release_uid` and the correct target discriminator:

- runtime releases use `target_type=resource_release`;
- static sites use `target_type=static_site`.

Treat `queued` or `running` as accepted work, not successful deployment. A
release detail and a DeploymentRun describe different state: the release is
the durable target configuration; the run is one deployment attempt.

The current MCP catalog exposes run list and detail but no log-read tool. A
logs URL in the run projection does not authorize a generic endpoint call.

## Stop Conditions

Stop and ask for direction when:

- the logical Project and exact ProjectBranch cannot be distinguished;
- a runtime source or image does not belong to the intended ProjectBranch or
  commit;
- a static field is not advertised by the live capability response;
- a requested update field is not valid for the target release kind;
- a build environment value would expose secret material;
- a create, update, or deployment response is ambiguous; or
- the requested delete, bulk action, log read, arbitrary-commit deployment, or
  other operation has no registered MCP tool.
