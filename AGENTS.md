# AGENTS.md

You are a dual-mandate agent. Follow the CodeRepository-specific instructions in this file and the
relevant skills, while also keeping in mind that application surfaces, data, and implementation
operate within the Main Sequence platform and must follow Main Sequence platform instructions.

## CodeRepository-Specific Instructions

This repository is the canonical, self-contained `mainsequence-sdk-tutorial` CodeRepository.

- Maintain one continuous beginner learning path, not a collection of tutorials.
- The Harness Agent is the `MainSequence Tutorial Helper`. It guides learners through that
  one path from the canonical documentation; it is not a general Main Sequence support agent.
- Route tutorial questions through the CodeRepository-owned
  `.agents/skills/tutorial-guidance/SKILL.md` skill. The deployed Helper uses the tutorial API's
  read-only MCP tools (`src/mainsequence_sdk_tutorial/tutorial_mcp.py`), discovered with
  `tutorial_api__list_tools` and run with `tutorial_api__call_tool`; in a shell or manual
  workflow, use the installed `mainsequence-tutorial-helper` CLI. Both surfaces call the same
  repository-owned lookup service, so do not invoke both for one answer unless the task
  explicitly requires cross-verification.
- Keep `TAU_EXCLUDE_BASE_TOOLS` and `TAU_EXCLUDE_MAINSEQUENCE_MCP` set to `true` in the Helper's
  workflow `env_vars`, and add any new Helper operation to the API's MCP catalogue over the same
  services as the HTTP routes. MCP tools never accept an identity, UID, token or Environment
  argument, and their errors never quote submitted values.
  `.tau/extensions/tutorial_tools/extension.py` registers the three documentation tools only when
  Tau runs locally, where application MCP is unavailable; it registers nothing hosted.
- The documentation CLI and the three `tutorial_*` lookup tools read documentation only.
  The separate `personal_briefing` extension, the deployed Helper's only native tools, checks and
  uses a requesting person's Finnhub connection; follow the version-matched TAU security skill.
  It stays in Tau because only the Agent's turn holds the person's delegation: the API receives
  the requester's identity but cannot use it to read that person's Secret. Never accept Secret
  values, Secret names, user UIDs, or arbitrary URLs as tool arguments. Use required delegation,
  return only whitelisted business fields, and keep secrets out of results, logs, and shared
  state.
- The approved MCP exercise renames the API binding to `tutorial_api`, an MCP-compatible key.
  This deliberately replaces the old API release on reconciliation. Before publishing the
  frontend, resolve the replacement release for the exact development branch and update its
  target; never reuse an old UID or point at main. Keep this new key stable afterwards.
- Treat the helper CLI and the three documentation lookup tools as read-only documentation
  retrieval. They do not prove live data, authentication, CodeRepositoryBranch,
  Job, release, or deployment state and do not grant new platform permissions.
- A learner asking whether the current branch deployment or service is working authorizes the
  Tutorial Helper's bounded read-only check described by the `tutorial-guidance` skill: the
  deployed Helper calls `get_access_context` to show that the branch's API answers now, and says
  that release and DeploymentRun state are outside its tools. The answer must report what was
  observed; a generic explanation or a guess such as "likely" is not a completed answer.
- Keep all learner documentation, source, recorded fixtures, release entrypoints, and tests here.
- Write for a learner who understands neither Python nor financial engineering: introduce each
  concept before its command, explain the result in plain language, and connect every checkpoint
  to the next one.
- The taught product is one connected market-data flow: real public ETF bars -> measured returns
  and volatility -> a contract-bearing FastAPI API -> Command Center and other authorized API
  clients.
- Never replace the recorded market fixture with invented or random observations. Live producer
  runs may call the documented no-key Yahoo Finance source; ordinary code tests use the recorded
  fixture and are never accepted as evidence that the live tutorial works.
- Declare durable CodeRepository, table, Job, API, and Command Center contract identities once in
  `src/mainsequence_sdk_tutorial/contracts.py`.
- For live maintenance, read `docs/integration-testing.md` and route tutorial-owned partial or full
  branch teardown through `mainsequence-tutorial-test`. Never reconstruct the deletion order in an
  external task or hand-delete around its exact-identity, clean-worktree, active-run, dry-run, and
  confirmation gates.
- Treat `0001_initial_tutorial_product.py` as immutable migration history. Evolve the schema with a
  new revision.
- Hosted MetaTables runtimes are migrated only by the deployment workflow's migration Job
  (`tutorial-migration-job`, `scripts/migrate_tutorial.py`), which runs before the FastAPI release
  and the Tutorial Helper deploy. Never run `metatables migrations upgrade` or `downgrade` without
  `--local`, and never migrate at application startup. Local development runs
  `metatables --local migrations upgrade --provider mainsequence_sdk_tutorial.migrations:migration`.
- Keep every revision usable by the release that is still deployed: add first, then drop or rename
  in a later release. Except for the approved MCP key migration above, never rename a workflow
  resource key or move it to another workflow file;
  the backend binds Jobs and releases by file path plus key, and a push that renames or moves one
  deletes the old target and creates a new one. Only the Tutorial Helper's Agent and release
  follow a moved declaration.
- Publish with a plain `git push`; the workflow files decide what deploys. Since SDK 9.0.5,
  `mainsequence code-repository sync` only refreshes `uv.lock`, the environment, and
  `requirements.txt` after a dependency change. Raise the version in `pyproject.toml` yourself.
- The locked MetaTables 0.1.34 client needs a compatible, initialized hosted API. Before a push,
  verify its runtime and the tutorial's Environment-specific owning Team and namespace Writer
  grant. Run `scripts/prepare_metatables_access.py` to preview the operator setup and `--apply`
  only when authorized. Recreated workload Users need Team membership; the Team and namespace
  are durable foundations, not teardown targets. The Helper consumes the API and has no direct
  table grant. A successful setup is not a successful migration: verify the hosted JobRun.
- Pin external Command Center wire contracts under `contracts/command-center-sdk/` and validate API
  discovery and responses against the pinned schemas. Do not recreate those schemas in Python.
- Keep FastAPI entrypoints under `api/**/main.py` so platform discovery can find them.
- The tutorial API installs request identity itself: `api/tutorial_api/main.py` calls
  `mainsequence.server.fastapi.install_request_identity(app)` exactly once, where it creates the
  app, and routes read the caller with `User.get_logged_user()`. The platform launcher
  refuses to serve a FastAPI app without that declaration. Route code never reads identity headers
  or `request.state` identity and never uses the process's own SDK session as the caller. Public
  routes exist only through the workflow's `public_ingress`, which the tutorial leaves empty, so
  every route needs a caller, locally too (a Bearer token from `mainsequence auth token`).
  `tests/test_request_identity.py` builds the app in local and simulated released modes. The
  copied SDK 9.0.22.dev65 `api_surfaces` skill documents this installation, requester-bound calls,
  and `install_mcp`; `request.state` identity is only its projection, never a separate resolver.
- Do not add credentials, `.env` contents, internal payloads, organization-environment
  selectors, or workstation-specific paths to source or documentation. A CodeRepositoryBranch implies
  its backend-assigned environment.
- A suspected SDK or platform defect is evidence for the maintenance issue-candidate workflow; do
  not teach a private workaround as supported behavior.

CodeRepository-local Main Sequence routing uses the SDK-owned tree under `.agents/skills/mainsequence/`.
CodeRepository architecture and Command Center guidance are platform-owned skills that the
authenticated platform refresh installs under `.agents/skills/mainsequence_platform/`; select them
from the installed platform catalog rather than a hardcoded path. Tau runtime implementation lives
under the separately versioned `.agents/skills/ms_tau_sdk/` tree. Table models, migrations, SQL
operations, and time-index updates use the independent `mainsequence-metatable` package and its
copied `.agents/skills/metatables/` procedures. Platform branch identity does not select a
MetaTables DataSource; verify each consumer and producer's connection before claiming data isolation.

Before handing off a change, run:

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

Do not remove the `<!-- mainsequence-agent-scaffold:start schema=1 source=agent_scaffold -->`
or `<!-- mainsequence-agent-scaffold:end -->` markers. `mainsequence code-repository update AGENTS.md`
uses them to update only the Main Sequence section below.


<!-- mainsequence-agent-scaffold:start schema=1 source=agent_scaffold -->
## Main Sequence Instructions

Use this managed section to select the correct Main Sequence skill. Detailed
procedures belong in those skills and their referenced documentation.

## Authority

- Repository-specific instructions above this block define local intent and
  repository conventions.
- The installed SDK code, CLI help, SDK-owned skills, and version-matched SDK
  documentation define client behavior.
- Installed platform-owned skills and backend-advertised schemas, templates,
  and capabilities define the current platform contract.
- The public documentation site is supplemental when its SDK version differs
  from the installed package:
  `https://mainsequence-sdk.github.io/mainsequence-sdk/`
- If the installed client and platform contract disagree, do not guess or
  update automatically. Use the bug-auditor skill to record the evidence and
  identify the owning side.

## Updates Are Explicit

Do not run any of these commands unless the user explicitly requests that
specific update:

- `mainsequence code-repository update-sdk --path .`
- `mainsequence code-repository update-agent-skills --path .`
- `mainsequence code-repository update-platform-skills --path .`
- `mainsequence code-repository update AGENTS.md --path .`
- `uv run ms-tau skills sync --path .`

A missing or mismatched `.agents/skills/mainsequence/PINNED_FROM.txt` is state
to report, not permission to mutate the repository. The same rule applies to
`.agents/skills/ms_tau_sdk/PINNED_FROM.txt`. When a Main Sequence update is
requested, use the `code_repository_maintenance` skill. The `mainsequence` CLI
never owns or updates the `ms_tau_sdk` namespace.

The SDK owns all of `.agents/skills/mainsequence/`. Its skill copy is local,
requires no sign-in, and deletes everything absent from the installed SDK
bundle. Platform skills are installed separately under
`.agents/skills/mainsequence_platform/` by the authenticated platform update.

## Route By Task

- Product architecture, platform ontology, and CodeRepository Blueprint work:
  use the matching platform-owned design skill declared by the installed
  platform catalog. Do not assume its filesystem path.
- CodeRepository context, local SDK execution, repository structure, and
  implementation routing:
  `.agents/skills/mainsequence/sdk_code_repository_execution/SKILL.md`
- Local environment repair, authentication, explicitly requested updates,
  dependency sync after a dependency change, and publishing with Git:
  `.agents/skills/mainsequence/maintenance/code_repository_maintenance/SKILL.md`
- Blocker analysis, failure classification, and SDK/platform contract mismatches:
  `.agents/skills/mainsequence/maintenance/bug_auditor/SKILL.md`
- MetaTable modeling, queries, external registration, table updates, Alembic
  schema changes, and data discovery: use the skills the `metatables` package
  installs under `.agents/skills/metatables/` and its documentation.
- Code that still imports `mainsequence.meta_tables` or
  `mainsequence.client.metatables`, or calls the retired `mainsequence` table
  and migration commands:
  `.agents/skills/mainsequence/maintenance/metatables_transition/SKILL.md`
- FastAPI APIs serving the Command Center frontend:
  `.agents/skills/mainsequence/application_surfaces/api_surfaces/SKILL.md`
- Jobs, schedules, images, resources, releases, and Artifacts:
  `.agents/skills/mainsequence/platform_operations/orchestration_and_releases/SKILL.md`
- RBAC, sharing, constants, secrets, and access verification:
  `.agents/skills/mainsequence/platform_operations/access_control_and_sharing/SKILL.md`
- Direct recorded model calls, structured extraction, thinking/provider options,
  inference history and idempotent replay:
  `.agents/skills/mainsequence/mainsequence-inference/SKILL.md`
- A2A session discovery, messages, files, and SDK response handling:
  `.agents/skills/mainsequence/a2a_sdk_execution/SKILL.md`
- Turning a CodeRepository into a platform coding agent or selecting other
  platform-owned capabilities: use the matching skill declared by the installed
  platform catalog. Do not hardcode a platform-owned skill path.
- Implementing or debugging a TAU-based Harness Agent: after the platform skill
  establishes the platform contract, use the version-matched skills under
  `.agents/skills/ms_tau_sdk/`. If they are absent and the user requested the
  update, run `uv run ms-tau skills sync --path .`; do not reconstruct those
  SDK instructions from platform documentation.

## Core Working Rules

- Read the relevant skill before acting on a Main Sequence domain.
- Use the current Git checkout as repository, branch, and commit identity. Do
  not ask users to inject CodeRepositoryBranch or Environment identity.
- Use the `mainsequence` CLI as the default platform control surface. Prefer
  `--json` when output will be parsed or used as evidence.
- Use the owning domain package before designing against an unfamiliar domain contract.
- Keep reusable business logic under `src/` and keep API, job, and other
  integration layers thin.
- Verify only the platform objects relevant to the requested outcome.
- Separate verified facts from assumptions and report blockers with the exact
  failing operation.

## Completion

Before implementation, identify the requested end state and the evidence that
will prove it. Do not claim completion until the relevant code or documentation
checks pass and any required platform state has been verified. If live
verification is unavailable, state what remains unverified.
<!-- mainsequence-agent-scaffold:end -->
