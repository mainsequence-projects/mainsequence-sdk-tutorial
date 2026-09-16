---
name: image-local-debugging
description: Debug a Main Sequence project or Harness Agent locally from its workspace, and select or pull an exact base or project image only when container-level reproduction is needed.
---

# Main Sequence Local Debugging

Use this skill when a developer wants to run or inspect a CodeRepository locally.
Read `mainsequence://platform/ontology` first.

## Prefer The Workspace

A Harness Agent is the project's locked `ms-tau-sdk` dependency, not a separate
downloadable executor image. The default debugging loop is:

```bash
uv sync --locked
uv run ms-tau
```

Run from the repository workspace so project source, its lock, `.tau`
configuration, and extensions resolve normally. When the project exposes an
ASGI factory, it may instead run that factory with the project's chosen local
ASGI command.

Do not discover, pull, or assemble an Astro, Harness Agent, executor, overlay,
or SDK image. Do not mount the repository into a separately versioned agent
runtime. Purely local tests and code paths need no backend runtime credential.

## Use An Image Only For Container Reproduction

When the developer explicitly needs the exact container environment:

- use `code_repository_base_image.list/get` for the Python or Vite/Node base;
- use `code_repository_image.list/get` for the ordinary project image;
- prefer the exact public UID shown by discovery; and
- use `pull_latest` only for the ready image at the branch's persisted current
  commit. The response still resolves to one exact UID and sha256 digest.

Harness Agent and FastAPI releases use the ordinary project image. They are not
separate downloadable image kinds.

Call the matching pull operation:

- `code_repository_base_image.pull` or `.pull_latest`;
- `code_repository_image.pull` or `.pull_latest`.

Use the returned registry credentials only with the developer's chosen OCI
client. Pull `image_reference` exactly, including its digest. The password is
temporary and pull-only; never place it in source, project configuration,
skills, logs, or messages.

## Filesystem Contract

### Python base

- work/mount path: `/workspace`
- user: `10000:10000`
- virtual environment: `/opt/venv`
- project source is absent

### Vite/Node base

- work/mount path: `/home/node`
- user: `node`
- project source is absent

### Python project image

- work/mount path: `/workspace`
- user: `10000:10000`
- virtual environment: `/opt/venv`
- project source is present

Mounting local source over `/workspace` hides built source while retaining
dependencies in `/opt/venv`. Dependency changes require an intentional local
environment update or a project-image rebuild; the downloaded artifact stays
immutable.

## Optional Development Runtime Authentication

If local execution must call authenticated Main Sequence APIs, first deploy or
resolve the branch Harness Agent, then create a short-lived development runtime
grant for that Agent and branch. The grant may record an exact project image
and digest, but no executor image is required.

MCP receives only the non-secret grant projection. The same authenticated User
redeems it once through the direct API while the issuing login session remains
active. Supply the returned runtime credential ID and one-time secret directly
to the local process. Never write them to project source, workflow YAML, `.tau`,
logs, MCP messages, or an image.

The development identity is not a deployed service, does not create an Agent
or AgentSession, cannot mint another development credential, and grants only
the issuing User's existing operations within the exact branch and
Organization Environment.

## Security Boundary

Pull access is limited to the backend-attested immutable OCI manifest graph and
cannot list, push, delete, or pull another artifact. Never treat a tag as
identity, ask for provider registry credentials, or inject a production runtime
token to make a local process appear deployed.
