# MainSequence SDK tutorial design contract

## Status

**Implemented in the canonical tutorial CodeRepository. Every maintenance run must re-verify the code,
live platform flow, external data source, Command Center integration, and beginner experience.**

The data-package migration baseline was checked on 2026-10-01 against:

- published `mainsequence` SDK `9.0.1` and `mainsequence-metatable` `0.1.5`, installed
  from the tutorial lock without a source override;
- client-owned migration acceptance against a fresh, initialized local SQLite API:
  application revisions `0001` through `0003`, six active provider bindings, real Yahoo
  ingestion, independently checked measurements, repeated updates and migration head,
  authenticated developer preferences, and unchanged source/binding/data/profile fingerprints
  after restarting the API before any new writes;
- the copied MetaTables skills recorded in `.agents/skills/metatables/PINNED_FROM.txt`;
  the Main Sequence managed skill pin records its own version and is not deployment evidence;
- the deployed platform ontology whose strict Organization Environment normalization supersedes
  Organization-global operational-resource fallback and whose signed-push CodeRepositoryBranch creation
  lifecycle is active;
- `yfinance` `1.5.2` for the live educational source and recorded fixture;
- Command Center SDK commit `14bddb3ed97bebecb4d25a832fa705f2b8e610ec` for the vendored wire
  contracts.

These values are provenance, not permanent claims of compatibility. A maintenance run records the
versions and commits it actually verifies.

Each branch pins its packages exactly. The dependency refresh on 2026-10-21 moved development;
`main` records its own stable pins:

| Branch | Main Sequence SDK | Tau SDK | MetaTables |
| --- | --- | --- | --- |
| development (2026-10-21) | 9.0.31.dev75 | 2.0.23.dev75 | 0.1.51 |
| main (2026-10-16) | 9.0.27 | 2.0.17 | 0.1.39 |
| development (2026-10-16) | 9.0.27.dev71 | 2.0.17.dev67 | 0.1.37 |

SDK builds from `9.0.30.dev74` on, and 9.0.30 itself, removed `ShareableObjectMixin`, which every
MetaTables client from 0.1.20 to 0.1.50 imports. MetaTables 0.1.51 is the first client that works
with them, and its requirement `mainsequence[mcp]>=9.0.29,<10` admits `9.0.31.dev75`. Never pair
those SDK builds with an older MetaTables client, never use MetaTables 0.1.47 (its client fails
with `ApiResolutionError`), and never replace development's SDK with stable or override package
requirements. Tau `2.0.21` changed `list_task_messages()` to take the Task and a `history_length`;
this repository has no caller. The `mcp` extra installs MCP Python SDK 2.x. Copied SDK, Tau and
MetaTables skills match each lock.

The 2026-10-21 development combination has passed the ordinary code tests only. Its local SQLite
gate and hosted acceptance must be run and recorded before it is called verified.

The 2026-10-16 combinations passed the real local tutorial on separate fresh SQLite
runtimes: system revision `0013_security_check`, application revision `0003`, six active
provider bindings, 594 Yahoo market-bar rows and 534 metric rows. Repeated seeds, updates,
independently recomputed measurements, caller preferences and repeated migrations passed.
After restart, read-only fingerprints of source, bindings, rows and preferences were unchanged
before any new write. This verifies the published startup fix independently on both branches.

Both hosted MetaTables APIs now accept the authenticated maintainer and report their correct,
separate Environment, a ready PostgreSQL runtime and no pending system migrations. Full
read-only branch inventories succeed. The previous caller-assertion 401 no longer reproduces.

MCP execution through the installed developer-tools connector remains blocked by
[mainsequence-devtools #6](https://github.com/mainsequence-sdk/mainsequence-devtools/issues/6):
discovery works, but its release-detail parser incorrectly requires a list-only display name.
These results are not deployment, frontend, MCP tool-call or Agent acceptance; the maintenance
run must record those gates independently at the exact published tutorial commit.

Historical evidence: the earlier `main` lock resolved `9.0.6` and `0.1.20`, with TAU
`1.2.14`. On 2026-10-04 that lock passed the live local gate against a fresh local SQLite
runtime initialized to MetaTables system revision `0010_cascade_targets`, with the local API
started against the development platform backend: application revisions `0001` through `0003`,
six active provider bindings, real Yahoo ingestion (567 market-bar and 507 market-metric rows),
independently checked measurements, repeated updates and an instrument seed repeated without
duplicates, a repeated `migrations upgrade head` that did not migrate again, and the
authenticated developer's preferences. After an API restart and before any new write, the same
DataSource still held the six active bindings, identical market rows and the saved profile. The
deployment migration Job script, run against that runtime through `configure_local_client()`,
reported `0003 (already current)`. The impact pre-flight and a refused instrument delete
(`FOREIGN KEY constraint failed`, all rows kept) confirmed the
[instrument foreign keys](#instrument-foreign-keys). The same run checked the `0.1.20` local
API: the launcher published `server.json` in the local storage folder, a second
`serve --local` reported `MetaTables API already running` and exited, a client from another
checkout at the previous commit reached the same DataSource without an API restart, and a
stopped launcher removed `server.json`. Offline, the lock also passes Gate A, and the workflow
passes a replay of the backend's workflow validator, including `validate_execution`. A deployment
of this lock needs the Environment's MetaTables API on `0.1.19` or later; see
[application migration execution](#application-migration-execution).

The previous lock, `9.0.5` and `0.1.18`, passed the same live local gate on 2026-10-03, without
the `0.1.20` local API checks. The platform and Command Center items in the list above were not
re-checked on either date.

On 2026-10-04 the API adopted the SDK `9.0.6` [request identity](#request-identity) that the platform launcher requires before it serves any FastAPI app; without it, every new API
revision stopped at startup with `Application request identity is not installed`. Repository
tests cover the installed declaration, caller resolution and rejection in both modes, and the
WebSocket identity contract. The launcher's startup checks accepted the app in a simulated
hosted environment, and local-mode resolution was checked against the development backend. No
hosted deployment of this change has been observed. Released HTTP requests also depend on the
platform gateway forwarding the signed caller assertion, which is a platform rollout outside
this repository.
Passing this live local gate does not verify hosted deployments, branch delivery, database-specific
permissions, WebSocket gateways or agent communication.

## Purpose

The repository owns one complete tutorial, not a gallery of examples. The learner builds one
coherent market-data product from source to operation:

```text
real ETF bars → published market-bar table → measured market metrics
              → contract-bearing FastAPI → Command Center and other authorized API clients
              → trusted request user → application-owned preferences → personalized response
              → query-driven or explicit API refresh → existing branch Job → JobRun
              → authenticated WebSocket → live status for that exact branch-owned JobRun
              → interactive WebSocket → simulated price → live graph and recent-price table
              → versioned image, scheduled Job, JobRun, and branch-owned releases
              → visible CodeRepositoryBranch and Organization Environment resolution
              → automatic FastAPI rotation across main and development
              → CodeRepository-backed Tutorial Helper over the canonical documentation
```

The tutorial has eleven independent obligations:

1. **Data truth:** source observations are real, attributable, and never random.
2. **Analytical truth:** the transformation has an understandable real-world meaning and is
   calculated correctly.
3. **Platform truth:** CodeRepositoryBranch context, Jobs, and releases use Main Sequence contracts.
   Tables, migrations, and TimeIndexTableUpdaters use the independent MetaTables API/client contracts.
4. **Consumer truth:** FastAPI implements pinned Command Center wire contracts, and every client
   uses that API instead of reading tutorial tables directly.
5. **Beginner truth:** a non-developer can follow the flow, understand why each concept exists, and
   interpret the result.
6. **Delivery truth:** every declared release follows repository events automatically, and every
   claimed rotation is tied to one exact commit and successful DeploymentRun.
7. **Agent truth:** the CodeRepository-backed helper retrieves the canonical tutorial through a real,
   read-only tool and never presents documentation lookup as live platform verification.
8. **Personalization truth:** Main Sequence supplies trusted request identity, while the tutorial
   application owns only its own preference fields and can read or change only the caller's row.
9. **Runtime refresh truth:** the API can recognize empty or stale market data, start the existing
   branch-owned Job, and expose its JobRun without moving producer logic into the request handler.
10. **Environment truth:** the API can explain its backend-derived CodeRepository, CodeRepositoryBranch, and
    Organization Environment without accepting a selector. Data isolation is a separate obligation:
    verify that main and development connect to distinct intended MetaTables DataSources.
11. **Realtime truth:** the same FastAPI release can both stream status changes for one exact
    branch-owned JobRun and run a bounded start/stop simulated-price stream, using
    platform-authenticated WebSocket identity and a fresh browser ticket for each path without
    creating another release or exposing credentials.

Passing one obligation never implies the others pass.

## Canonical CodeRepository boundary

The tutorial is self-contained in the CodeRepository named `mainsequence-sdk-tutorial`. It owns its
documentation, source, migrations, test fixture, API, scripts, tests, and pinned
consumer contracts. Required learner files must not be copied from another repository during the
tutorial.

The CodeRepositoryBranch implies its backend-assigned Organization Environment. Learner code and API
payloads never supply `organization_environment_uid`. The complete tutorial uses two
branches of this one logical CodeRepository:

| Repository branch | Backend assignment | Tutorial experience |
|---|---|---|
| `main` | Organization's production environment | Stable API experience |
| `development` | Non-production environment whose immutable required branch is exact `development` | Visible `DEVELOPMENT PREVIEW` API response |

The Organization administrator creates the non-production environment before the branch is used.
The backend resolves the CodeRepositoryBranch assignment from the exact branch name; the learner never
selects, patches, or copies an environment UID.

Signed-push provisioning of an unknown CodeRepositoryBranch is deployed. The Organization administrator
must first create an Environment whose immutable required repository branch is exact
`development`. A later signed push can then create the missing sibling CodeRepositoryBranch and reconcile
its repository workflow. If that Environment does not exist, the push is ignored with
`organization_environment_not_configured`; it never falls back to production and never creates an
Environment.

The starting state is a verified local checkout of:

```text
CodeRepository name: mainsequence-sdk-tutorial
CodeRepository UID: 6ef49578-7630-45a9-b968-5f00fb8f1ff9
Repository: mainsequence-projects/mainsequence-sdk-tutorial
Branch: main
```

Unknown ownership, ambiguous CodeRepository identity, unauthorized environment, or unexplained dirty Git
state blocks shared-state execution.

## Maintenance integration-test contract

The repository owns its live integration inventory, partial-teardown, full-teardown, resume, and
rebuilt-inventory acceptance procedure. The canonical operator documentation is
`docs/integration-testing.md`, and the executable interface is `mainsequence-tutorial-test`.
External maintenance automation may invoke that interface and retain its evidence; it must not
maintain another resource-selection or deletion algorithm.

The evaluation system has three live layers with different cost and authority:

1. live inventory reads and normalizes the exact current Git-resolved CodeRepositoryBranch state without
   mutation;
2. partial teardown selects and rebuilds one component while preserving every unselected tutorial
   component;
3. a full cold rebuild removes and recreates all tutorial-owned operational state in one branch.

An evaluation that does not contact the configured backend is not a tutorial evaluation. Local
code checks may catch repository defects before live execution, but they satisfy no platform
checkpoint and contribute no passing live evidence.

During blocker investigation, use the narrowest partial profile that reproduces the failed
contract. Before the complete maintenance run can pass, perform one full cold rebuild of
`development` and one of `main`, then re-run the cross-branch, consumer, JobRun, and agent gates.
Repeated full rebuilds are not a substitute for resuming the exact interrupted durable operation.

Inventory schema 6 seals coverage as `full` or `deployments`. Full inventory includes both live
platform and MetaTables discovery and fails if either is unavailable. Explicit deployment-only
inventory skips table discovery, records data as not checked, permits only non-data teardown
profiles, and cannot pass complete rebuilt-tutorial acceptance. The runner re-derives the exact
action list from the sealed inventory/profile before execution and restores scope from the plan
on resume. A data-service outage must not block independently authorized deployment cleanup or
silently turn partial cleanup into a full-reset claim. Read-only live preflight tests contact the
real backend; destructive proof remains the confirmed runner execution.

Every destructive run is plan-based. A read-only inventory records public UIDs, CodeRepositoryBranch and
Environment ownership for platform objects, MetaTables API endpoint and DataSource ownership for
tables, dependencies, active-run state, Git revision, and a stable hash. Applying
the plan requires the exact backend origin, canonical CodeRepository UID, and plan hash; table
deletions additionally require the exact API endpoint and DataSource UID. It also requires
a clean worktree, no active tutorial JobRun or DeploymentRun, and unchanged inventory. The journal
persists each result before the next action so a later process resumes rather than repeating
successful deletes.

Partial profiles cover API, undeclared releases, scheduled pipeline, Harness Agent,
deployments (which also include the migration Job), and data. Full branch teardown composes
those same tested selectors. It removes releases before their generated Jobs, the pipeline and
migration Jobs and Harness Agent releases before project images, and provider tables before the
Alembic registry. The data target set comes from
`migration.metatable_models` plus the provider registry, so immutable migration history such as
the legacy daily-price table is included even though it is no longer a learner product table.

No profile deletes the logical CodeRepository, CodeRepositoryBranches, Organization Environments, Git state,
public catalog images, provider credentials, immutable run evidence, or another CodeRepository's state.
The runner uses supported SDK operations with normal protection checks. It never uses raw database
or Kubernetes deletion and never accepts an Environment selector. For an exact planned
Alembic-managed MetaTable UID, it uses the MetaTables client's explicitly confirmed cascade-delete operation with
the schema-management override enabled and both referencing-resource cascade options disabled.
It never overrides ordinary deletion protection or expands the target set beyond the reviewed plan.

The rebuilt-inventory gate proves exact durable target counts, automatic deployment policy, CORS,
complete migration-provider state, and exact-commit images and Jobs. It does not replace live API,
real-data, Command Center, CLI/MCP parity, or direct A2A evidence. Ordinary CI does not run or pass
the tutorial evaluation; live destructive execution requires a separately authorized backend.

## Agent-enriched CodeRepository contract

A supported CodeRepository checkout includes CodeRepository-specific instructions plus versioned Main Sequence
skills so a coding agent can work from current domain contracts instead of memory.

Required local artifacts are:

- `AGENTS.md`, the short developer instructions this CodeRepository owns entirely; SDK 9.0.24
  removed the managed Main Sequence block, and the maintainer rules live in `docs/maintainers.md`;
- `.agents/skills/mainsequence/PINNED_FROM.txt`, recording the SDK version that supplied the
  SDK-owned skills;
- `.agents/skills/mainsequence_platform/PINNED_FROM.txt`, recording the platform manifest, ontology,
  and resource hashes retrieved by the authenticated platform-skill refresh;
- `.agents/skills/ms_tau_sdk/PINNED_FROM.txt`, recording the exact Tau SDK version that supplied
  the local Tau development procedures;
- SDK-owned execution skills for CodeRepository setup, APIs, orchestration, and maintenance;
- `.agents/skills/metatables/PINNED_FROM.txt`, recording the exact `mainsequence-metatable`
  version that supplied the copied MetaTables skills;
- independent MetaTables skills for local runtime selection, tables, application migrations,
  sharing, TimeIndexTableUpdaters, and upgrading older applications;
- Tau SDK-owned skills for repository integration, local development, project customization, and
  the Tau side of A2A communication;
- platform-owned skills under `.agents/skills/mainsequence_platform/` for Organization
  Environments, Command Center connections, CodeRepository workflows, and resource releases.

The tutorial must explain the boundary accurately:

- skills guide the coding agent; they are not a runtime credential or business implementation;
- SDK skills own executable client behavior;
- platform skills own shared product concepts and lifecycle relationships;
- this repository owns product-specific identities, calculations, files, and learner wording;
- Command Center wire shapes remain owned by the pinned Command Center SDK contract bundle.

For a missing or intentionally stale pin, the supported refresh sequence is
`mainsequence code-repository update-sdk` (which also refreshes the SDK-owned skills;
`update-agent-skills` refreshes only them), then
`mainsequence code-repository update-platform-skills` (requires a signed-in session), followed by
`uv run ms-tau skills sync --path .` after the Tau SDK is installed and
`uv run metatables copy-metatables-skills --path .` after `mainsequence-metatable` is installed.
Routine runs must not refresh an already matching managed tree as a startup ritual.

## Tutorial Helper Harness Agent contract

The final application surface is a repository-backed Harness Agent named `MainSequence Tutorial
Helper`. Its scope is deliberately narrow: guide a beginner through this repository's one
continuous tutorial. It is not a general platform-support agent, financial adviser, or autonomous
operator.

The repository-owned source artifacts are:

- `.agents/agent_card.json`, containing the stable human-facing definition;
- `.agents/skills/tutorial-guidance/SKILL.md`, containing the teaching and retrieval workflow;
- `AGENTS.md`, the developer rules, which Tau also loads into the Helper's context, so it stays
  short and holds no runtime-only instructions; and
- `pyproject.toml` and `uv.lock`, selecting the installed `ms-tau-sdk` runtime;
- `api/tau/main.py`, exposing the workspace Harness Agent application;
- `.tau/SYSTEM.md`, the Tutorial Helper's system prompt, which replaces Tau's packaged
  general prompt;
- `src/mainsequence_sdk_tutorial/tutorial_mcp.py`, the tutorial API's read-only MCP tool
  catalogue, which `api/tutorial_api/main.py` serves at `/mcp`;
- `.tau/extensions/tutorial_tools/extension.py`, registering the documentation tools in a local
  Tau session only;
- `src/mainsequence_sdk_tutorial/tutorial_lookup.py`, containing the shared
  deterministic lookup behavior; and
- the `mainsequence-tutorial-helper` executable interface.

The lookup service has three adapters. They expose the same read-only behavior to
different callers rather than maintaining separate implementations:

| Surface | Intended caller | Interface | Result | Side effect |
|---|---|---|---|---|
| CLI | Learner, maintainer, shell automation | `mainsequence-tutorial-helper checkpoints/show/search --json` | JSON written to the terminal | None |
| API MCP tools | Deployed Helper through `tutorial_api__list_tools` and `tutorial_api__call_tool` | `tutorial_list_checkpoints`, `tutorial_get_checkpoint`, `tutorial_search` | JSON tool results | None |
| Local Tau tools | Tau running in local mode, where application MCP is unavailable | The same three tool names | Human-readable content plus structured tool details | None |

The CLI exists because a person can run and inspect a command directly. The
tool adapters exist because an agent should receive typed arguments, strict JSON
schemas, structured results, and a semantically visible tool call. Making the agent run a
generic shell command would hide that contract inside command text. The tools are not more
privileged than the CLI; all three call the same repository-owned lookup service and none may
access live platform state.

The documentation surface is three narrow operations instead of one action selector:

| Tool | Input | Structured result |
|---|---|---|
| `tutorial_list_checkpoints` | No arguments | Ordered checkpoint identities, titles, and anchors |
| `tutorial_get_checkpoint` | Non-negative integer `checkpoint` | Complete checkpoint Markdown plus its identity and anchor |
| `tutorial_search` | Non-empty `query`; optional `limit` from 1 through 10 | Ranked headings and bounded excerpts |

Every input object rejects additional properties. The tools accept no tutorial
path, credential, User, branch, or Organization Environment selector. Each
adapter imports the shared service by package name and must not mutate
`sys.path` or encode a workstation path. The Tau runtime owns
`PYTHONPATH=/workspace/src:/workspace` and discovers the local extension from
`.tau/extensions`; in a hosted runtime that extension registers nothing.

The tutorial API serves the Helper's tools from the same process as its HTTP routes.
`api/tutorial_api/main.py` installs request identity and then
`mainsequence.server.fastapi.install_mcp` with the stateless, JSON-answering `MCPServer` application
built by `tutorial_mcp.create_tutorial_mcp()`, so only an authenticated `POST /mcp` from the
release's own or CORS origin reaches a tool. The catalogue contains the three documentation tools
plus `get_access_context`, which reports the verified caller, the optional verified requester and
the answering branch, and `get_market_snapshot`, which reads the latest published SPY, QQQ or IWM
measurement without starting a Job. Every tool is read-only. Synchronous reads run in a worker
thread that keeps the request identity, and an argument error names the field without quoting
its value. All admitted callers read the same published documentation and measurements; no tool
accepts an identity, and the API never forwards a requester's delegation to the platform.

`docs/index.md` remains the learner source of truth. The tool retrieves text from it without
inventing answers, executing tutorial commands, reading credentials, or calling the platform. The
agent interprets that retrieved evidence in beginner language. In the deployed
Helper, the repository skill uses the API's MCP tools; in a shell or manual
workflow it uses the installed CLI. One answer does not invoke both unless the
requested work genuinely needs cross-verification. When a learner asks whether data,
authentication, a Job, release, or deployment is working now, the helper must say that lookup is
not live proof. The deployed Helper's own live check is a `get_access_context` call: its success
shows that this branch's tutorial API answered at that moment and names the branch. The Helper
has no platform tools, so release and DeploymentRun state stay outside what it can observe. A
session with platform access routes a separately authorized inspection through the applicable
managed Main Sequence skill.

The source card contains only stable repository-authored name, description, version, and
CodeRepository-owned skill metadata. The deployed runtime owns A2A interfaces, protocol and security
declarations, concrete runtime capabilities, tool schemas, extension diagnostics, loaded-tool
counts, and the tool-catalog digest. The Helper discovers its tools from the tutorial API's MCP
application at runtime; they are not listed as source-card skills. Neither the source card, CLI,
nor the tools select a CodeRepositoryBranch or Organization Environment. The deployed Harness
Agent derives that context from its persisted CodeRepositoryBranch.

The Harness Agent release is repository-managed. Each CodeRepositoryBranch first receives a push
containing `api/tau/main.py` so Main Sequence indexes that path for the exact commit. Its direct
workflow file, `.mainsequence/workflows/tutorial-releases.yaml`, then uses workflow API `3.0.0`
and declares
exactly one `kind: harness_agent` with that `source_path` and an explicit provider, model, and
thinking level. The workflow contains no platform UID. The Helper declares
`mcp_applications: [{resource: tutorial_api}]`, the `user` policy on `tutorial_api`,
`acts_for_requester: true`, and `TAU_EXCLUDE_BASE_TOOLS` and `TAU_EXCLUDE_MAINSEQUENCE_MCP` set to
`true`. Its model therefore sees only `tutorial_api__list_tools`, `tutorial_api__call_tool`,
Tau's skill-scoped `read`, the A2A Task controls, and the two personal-news tools. Only an
Organization administrator's push can turn on `acts_for_requester`; with it, a call serves the
person in the turn with that person's ordinary permissions. The API declares `mcp_enabled: true`.
Main Sequence resolves the indexed source and
creates and binds the Agent identity
and Harness Agent release for the branch whose repository event applies the file. `main` and
`development` therefore deploy independent helpers even though both use the same source card and
display name. The declaration enables automatic deployment and accepts every pushed commit;
repository processing builds the ordinary exact-commit project image in the helper's own
`agent_image` step, waits for `deploy_api` after migration and market population, creates an immutable release revision, deploys
it, and activates it after readiness succeeds.
Learner documentation links to [Main Sequence](https://main-sequence.app) only as the place to use
the verified deployed helper. It must not depend on screenshots or changeable interface navigation;
deployment remains repository-managed.

The workflow declaration and source card have different jobs. The source card states what the
helper truthfully does. The workflow states how the branch-owned helper is built, released, and
kept current. A valid file and successful workflow application prove configuration; the resulting
agent deployment run and runtime A2A Agent Card prove availability.

## Canonical product and identity contract

Durable identities are declared once in `src/mainsequence_sdk_tutorial/contracts.py`.

| Identity | Canonical value |
|---|---|
| Python package | `mainsequence_sdk_tutorial` |
| MetaTable namespace | `mainsequence-sdk-tutorial` |
| Instrument MetaTable | `mainsequence_sdk_tutorial__asset` |
| Daily market-bar TimeIndexMetaTable | `mainsequence_sdk_tutorial__daily_market_bar` |
| Daily market-metric TimeIndexMetaTable | `mainsequence_sdk_tutorial__daily_market_metric` |
| Tutorial user-profile MetaTable | `mainsequence_sdk_tutorial__user_profile` |
| Migration provider | `mainsequence_sdk_tutorial.migrations:migration` |
| Migration Job | `MainSequence SDK Tutorial - Migrations`, workflow key `tutorial-migration-job` |
| Migration Job entrypoint | `scripts/migrate_tutorial.py` |
| Symbols | `SPY`, `QQQ`, `IWM` |
| Source TimeIndexTableUpdater | `DailyMarketBar` |
| Transformation TimeIndexTableUpdater | `DailyMarketMetric` |
| Job | `MainSequence SDK Tutorial - Market Pipeline Update` |
| Job entrypoint | `scripts/market_pipeline_launcher.py` |
| Job schedule | Daily at `06:00 UTC` from the branch workflow |
| API freshness threshold | Strictly more than one day since the newest required observation |
| FastAPI entrypoint | `api/tutorial_api/main.py` |
| FastAPI workflow key and MCP tool prefix | `tutorial_api` |

Revision `0001` and its close-only table are immutable migration history. Revision `0002` adds the
real market tables, and revision `0003` adds the application-owned user-profile table. No current
TimeIndexTableUpdater, API operation, or checkpoint publishes to or teaches the legacy close-only
table as the product.

SDK 7 is a hard cut in the Python update-process vocabulary. The tutorial uses
`TimeIndexTableUpdater`, `TimeIndexTableUpdateConfig`, `output_table`, and
`TimeIndexTableRef.from_identifier(...)` directly and must not add aliases for the retired
pre-v7 names. This refactor does not change the current SQLAlchemy table shapes, so it does not
invent an empty Alembic revision; migration head remains `0003` until an actual schema change is
required.

### Instrument foreign keys

The market-bar, market-metric and legacy daily-price tables reference `Asset.asset_identifier`
with `ON DELETE RESTRICT`. This is the tutorial's choice: the database refuses to delete an
instrument while observations reference it, so removing an instrument can never silently remove
market history. The seed only inserts instruments or refreshes their names, and no checkpoint
deletes one.

It is not a MetaTables limitation. Since `mainsequence-metatable` 0.1.17, a foreign key may also
use `CASCADE`, `SET NULL` or `SET DEFAULT`; the referencing table's own foreign key decides what
happens to its rows. Since 0.1.18, write access to a table depends only on that table's own
grants, however many tables reference it.
`MetaTable.get_impact(action=...)` previews `delete_rows`, `update_keys` or `drop_table`: it lists
every table the action reaches and the effect on each, and reports cascade and `restrict` effects
as information, not blockers. For the instrument table, `delete_rows` lists the three `restrict`
edges; the delete itself then fails with a foreign-key error while those rows exist. With the
options teardown uses, which disable dropping referencing tables, the confirmed cascade delete
refuses to drop the instrument table (`retained_referencing_table`) while a referencing table
remains; teardown therefore removes the dependent tables first. A different foreign-key action
would be a schema change and needs a new revision; applied revisions stay immutable.

## Real market-data contract

### Application migration execution

The tutorial package owns the provider, models, revision files and version table. The MetaTables
client imports `mainsequence_sdk_tutorial.migrations:migration` and executes Alembic in the
application process. The selected API authorizes its runtime connection, reserves provider
bindings and finalizes physical contracts after the client closes its connection. Application
providers are not deployed to or allowlisted in the service.

The service's own catalog initialization is a separate admin-controlled history. Verify both:
catalog readiness and application revision `0003`. Reapplying the application head after data
and preference writes must preserve binding UIDs, source identity and rows. Keep applied
revisions immutable and serialize migration processes per provider/database. Connection
credentials stay private; the environment login's actual DDL privileges apply, not a presumed
catalog-grant sandbox. Do not present downgrade as routine beginner cleanup.

Hosted runtimes are migrated only by the migration Job in this repository's deployment workflow.
`scripts/migrate_tutorial.py` calls `metatables.upgrade_application` for every provider the
repository owns, in dependency order (today only `mainsequence_sdk_tutorial.migrations:migration`),
and prints one line per provider with its revision, whether it migrated, and the DataSource UID.
The workflow runs it from the candidate image after the `image` step and before both `deploy_api`
and `deploy_agent`; an exception fails the Job and blocks both rollouts while the previous releases
keep serving. A database already at head reports `already current`. No developer or agent session
runs `metatables migrations upgrade` or `downgrade` against a hosted runtime,
`mainsequence-tutorial-data migrate` refuses to run without `--local`, and no API or agent
entrypoint migrates at startup. Local development runs
`metatables --local migrations upgrade --provider mainsequence_sdk_tutorial.migrations:migration`.

Before publishing, verify the matching hosted MetaTables API (0.1.51 or newer), its initialized
runtime DataSource, and application access. Table access is MetaTables roles (ADR 0024), held per
Environment on the `mainsequence-sdk-tutorial` namespace and its tables:

| Workload | Role | Code that needs it |
| --- | --- | --- |
| migration Job | namespace `editor` | `scripts/migrate_tutorial.py` creates and migrates the tables |
| market Job | `editor` on `…__daily_market_bar` and `…__daily_market_metric`; `data_writer` on `…__asset` | `operations.run_market_pipeline` runs both updaters; `fixtures.seed_instruments` upserts the instruments |
| API | namespace `data_viewer`; `data_writer` on `…__user_profile` | `consumers.py` reads the published tables; `user_profiles.save_user_preferences` upserts a profile |
| Helper | none | it consumes the API, not the tables |

The namespace's owner grants these roles; workloads never grant and are never owner, and no
Organization-admin privilege is granted to a workload. In a new Environment the first migration
creates the namespace and gives the migration Job `editor`; a person who manages that Job grants
`owner` to themselves or to a people-only Team, then the owner grants the other roles. Both
existing tutorial namespaces predate roles: an Organization admin granted their first owner once,
and the owner replaces the converted Team `editor` binding with the roles above. A re-created
workload User needs its roles again; namespace ownership survives that change. No repository
script prepares the namespace or grants roles.

One namespace per application is this tutorial's recommended layout, not a
repository-to-namespace authorization rule. MetaTables checks caller identity,
Team membership and roles, not the claimed application or migration-provider
name. A provider's migration Job needs `editor` on every namespace it uses;
consumers that only read receive `data_viewer`. Native SQL ownership is a separate
prerequisite: roles do not transfer old physical tables to the configured migration
login, and reserved catalog bindings are not active-table acceptance evidence.

The [learner setup](index.md#give-each-workload-the-table-roles-it-needs) explains why service
discovery access and table roles are separate. A grant is not evidence of a successful workload
migration: require the exact-commit JobRun and six active provider bindings.

Because the previous release keeps serving during and after a rollout, every revision must stay
usable by it: add tables and nullable or defaulted columns first; drop or rename in a later release.
Redeploying an older image does not roll back the schema, and a hosted downgrade is a separately
requested operation, never a deployment step. Revisions are written once for the hosted engine;
raw PostgreSQL SQL must branch on `op.get_bind().dialect.name` so the same revision also runs on
local SQLite. Revisions `0001` through `0003` create tables from the SQLAlchemy models and need no
such branch.

Local acceptance starts with `mainsequence-tutorial-data --local verify` against a real initialized
SQLite API. It includes real Yahoo ingestion, independently checked measurements, repeat update,
profile persistence and repeat migration. This is a live local integration check, not an offline
substitute for deployed HTTP/WebSocket, branch delivery, hosted-dialect, or A2A evidence.

The live source uses the public `yfinance.download` API with:

- explicit SPY, QQQ, and IWM symbols;
- daily interval;
- `auto_adjust=False`, preserving both raw OHLC and adjusted close;
- actions disabled;
- an exclusive end at today's UTC boundary, so the current incomplete day is not requested;
- no API key or secret;
- a bounded timeout and deterministic single-threaded request.

The published grain is exactly `(time_index, asset_identifier)`. A row contains open, high, low,
close, adjusted close, and volume. `time_index` is the completed session date normalized to UTC.

Tests never call the provider. The recorded CSV fixture must include its symbols, date range,
retrieval date, package version, query settings, and source caveat. Replacing it with generated or
manually invented values is prohibited.

The tutorial states that `yfinance` is an educational convenience, is not affiliated with Yahoo,
and is not a guaranteed production market-data service.

## Transformation contract

`DailyMarketMetric` declares `DailyMarketBar` as an explicit dependency. The graph must be
deterministic and visible in code; the dependency may not be constructed conditionally inside
`update()`.

For each symbol, using adjusted close `P` and a 20-session window:

```text
daily_return[t] = P[t] / P[t-1] - 1
return_20d[t] = P[t] / P[t-20] - 1
realized_volatility_20d[t] = sample_std(last 20 daily returns) × sqrt(252)
```

The transformation publishes only rows with a complete window. Its output grain remains
`(time_index, asset_identifier)`. The tutorial explains the warm-up period and describes volatility
as variation, not as a forecast or investment recommendation.

An incremental run reads enough preceding history to rebuild the current window, then emits only
measurements after the stored progress. Rerunning the same completed source range must not create
duplicate rows.

That read goes through the MetaTables transfer contract, which caps every request at 60 seconds
on both the client and the server; clients cannot raise the cap. The first run reads every bar
since the start date, so `DailyMarketMetric` reads in pages of 100 rows within a 300-second
collection budget and retries a read once after `TransferDeadlineError` or
`TransferRetryExhausted`. A read has no side effects and returns the complete selection or raises.
A request that stalls past the cap on every attempt still fails the Job and blocks the rollout.
MetaTables 0.1.35 reports a read timeout as "Retry-After exceeds the remaining transfer
deadline" even when the server sent no `Retry-After`.

Each CodeRepositoryBranch declares the recurring market-pipeline Job in
`.mainsequence/workflows/tutorial-releases.yaml`. Repository processing owns its verified image,
and the daily schedule runs the complete dependency tree. Deploying the API does not execute the
producer by itself. A market query can, however, ask the platform to start that existing Job when
the required published data is empty or more than one day old. The request handler never performs
the Yahoo download or measurement calculation itself. Initial branch verification must trigger
one immediate JobRun and prove that every symbol has enough adjusted-close history for the
20-session warm-up.

## FastAPI and Command Center contract

The provider vendors the complete Command Center SDK contract directory from the exact commit
recorded in `contracts/command-center-sdk/PINNED_FROM.md`. Runtime validation resolves schemas from
the vendored manifest; Python code must not recreate a second schema definition.

The implemented contract roles are:

| Contract | Role |
|---|---|
| `command-center.adapter_from_api.discovery@v1` | Provider discovery response |
| `core.tabular_frame@v1` | Exact body returned by every declared query operation |

The provider exposes:

| Operation ID | Route | Meaning |
|---|---|---|
| `health` | `GET /health` | Process liveness only; not a data-access claim |
| `deploymentContext` | `GET /deployment-context` | Read-only Git-native CodeRepositoryBranch and branch-owned Organization Environment explanation |
| `listMarketBars` | `GET /market/bars` | Published OHLCV rows |
| `listMarketMetrics` | `GET /market/metrics` | Published derived measurements |
| `latestMarketSnapshot` | `GET /market/latest` | Latest bar joined to latest measurements by symbol |
| `runMarketRefresh` | `POST /market/refresh` | Explicitly ask the existing branch Job to run now |
| `getMarketRefreshStatus` | `GET /market/refresh/status` | Inspect the latest safe JobRun projection without starting work |
| Not in OpenAPI | `WS /ws/market-refresh/{job_run_uid}` | Stream status changes for one exact branch-owned JobRun |
| Not in OpenAPI | `WS /ws/random-walk` | Start and stop a bounded simulated-price stream for a graph and table |
| `getMyTutorialProfile` | `GET /me/` | Trusted request identity plus saved or default application preferences |
| `replaceMyTutorialProfile` | `PUT /me/profile` | Replace only the calling user's application preferences |

The well-known discovery route is
`/.well-known/command-center/connection-contract`. Query bodies already match
`core.tabular_frame@v1`; neither direct nor backend transport may extract, infer, coerce, or repair
arbitrary provider JSON.

The two HTTP refresh operations are application-owned operational API contracts. They appear in
the generated OpenAPI document and FastAPI `/docs`, but they are not mislabeled as Command Center
tabular query contracts. The WebSocket is also application-owned, but FastAPI WebSocket routes do
not appear in OpenAPI. Its path and event bodies are therefore documented explicitly below. These
surfaces let an authorized client request and observe work without forcing an operational action
into an unrelated frontend wire schema.

### API-driven market refresh contract

The daily 06:00 UTC schedule remains the baseline. Query-driven refresh is a recovery path, and
`POST /market/refresh` is an explicit operational path. Both operate the same workflow-declared
Job; neither creates a new Job.

The Job entrypoint must be self-contained in a newly provisioned branch environment. Before it
runs the updater dependency tree, it reapplies the idempotent SPY, QQQ, and IWM instrument seed.
This preserves the bar and metric foreign-key contract without requiring a human to repeat a
one-time tutorial command before an automatic schedule or API-triggered run can succeed.

For `GET /market/bars`, `GET /market/metrics`, and `GET /market/latest`, the API evaluates the
newest observation required by the requested symbol without treating a historical `start` or
`end` filter as the table's freshness boundary:

- data at most one day old is `fresh`, is returned immediately, and causes no Job API call;
- data strictly more than one day old is `stale`, remains visible, and may start one JobRun;
- missing required data is `empty`; the response becomes `loading` when a JobRun starts or is
  already active;
- a `PENDING` or `RUNNING` JobRun is reused instead of starting another;
- a successful run within the previous day suppresses repeated closed-market queries;
- a failed run receives a ten-minute cooldown so every query does not create another failure.

Every tabular response keeps the pinned `core.tabular_frame@v1` shape and uses its extensible
`meta` object for `meta.refresh`. That object reports `data_state`, `refresh_state`, trigger,
latest observation, optional JobRun UID/status, cooldown, and a beginner-readable message. The
supported refresh states are `not_needed`, `started`, `already_running`, `recently_succeeded`,
`recently_failed`, `unavailable`, and `failed`.

`POST /market/refresh` is intentionally different from the conditional query path: an
authenticated caller explicitly asks for a run, so fresh data does not suppress it. Active-run
deduplication still applies. The response names the requesting human from
`User.get_logged_user()`, resolved before any work starts, but the API's runtime SDK session
performs the branch-owned Job operation. The request accepts no user UID, Job UID, CodeRepositoryBranch UID,
Organization Environment UID, or platform credential. For this low-cost tutorial endpoint, the
route authorization policy is that every platform-authenticated caller allowed to invoke the
tutorial API may request its refresh.

`GET /market/refresh/status` returns the latest JobRun public UID, status, start/end times,
response status, trigger label, and commit hash. It omits numeric trigger IDs, captured error text,
credentials, and runtime-only objects. It never starts a run.

Manual refresh, status inspection, and the JobRun WebSocket must not read market tables. They
report `data_state: "unknown"` and `latest_observation_at: null`, independently of whether a
MetaTables read would succeed. `empty` means an observed empty dataset, never an unattempted or
failed read. Only data-query routes classify observed rows as fresh/stale/empty. Query-driven
refresh requires observations; missing observations must not be treated as permission to start a
Job. Control-plane inspection/start failures retain structured, sanitized error codes, with no
blind retry of the non-idempotent start. Consumers accept `unknown` on refresh responses and
WebSocket events without treating it as failed work or a successful data read.

### Realtime market-refresh contract

The WebSocket makes the existing refresh example easier to understand; it does not create another
producer or another deployment. The learner first calls `POST /market/refresh`, takes the returned
public `job_run_uid`, and then watches:

```text
/ws/market-refresh/{job_run_uid}
```

The route resolves the tutorial market Job from the deployed runtime's CodeRepositoryBranch and
accepts the connection only when that exact JobRun belongs to the resolved branch-owned Job. A
caller may supply the public JobRun UID returned by the API, but never supplies a Job UID,
CodeRepositoryBranch UID, Organization Environment UID, user UID, credential, or ticket in an
application message.

Main Sequence authenticates the WebSocket before CodeRepository code runs: the gateway validates
and consumes the ticket and forwards the human in its trusted identity headers. The application's
[request identity](#request-identity) binds that human for the life of the connection and closes a
connection that arrives without a valid identity before the route runs. The route reads the human
with `User.get_logged_user()`, the same call the HTTP routes use, and parses no identity or
authorization header. Browser clients obtain a short-lived, one-time ticket from the platform for
the exact FastAPI release, browser Origin, and WebSocket path. The ticket travels as the reserved
WebSocket subprotocol and must never be placed in a URL, query string, event body, log, or tutorial
example. A client offers that subprotocol first and the fixed platform value
`mainsequence.ws-bridge.v1` second; the gateway refuses a ticket handshake without the second value.

After acceptance, the API sends application-owned JSON events:

| Event | Meaning |
|---|---|
| `connection.ready` | The authenticated viewer, branch name, exact JobRun, and current data state are ready |
| `market_refresh.status` | The exact JobRun changed between active states such as `PENDING` and `RUNNING` |
| `market_refresh.finished` | The JobRun reached `SUCCEEDED`, `FAILED`, `ABORTED`, or `UNKNOWN` and the API closes normally |
| `market_refresh.error` | The accepted connection can no longer inspect its JobRun and closes with a server error |
| `market_refresh.watch_window_elapsed` | The four-minute tutorial watch ended while work remained active; reconnect with a new ticket |

Every event includes only the viewer's public UID and optional username, the repository branch,
data freshness, the public JobRun projection, and a beginner-readable message. The stream does not
contain credentials, internal IDs, Environment selectors, captured error text, or market rows.
It polls the existing JobRun API only for this bounded educational example; it is not presented as
a general event bus.

The browser Origin must match the FastAPI release's persisted `cors_allowed_origins`. HTTP CORS
middleware is not WebSocket authorization. The platform gateway validates and consumes the ticket,
strips its reserved subprotocol, injects trusted identity, and then forwards the upgraded connection
to the same FastAPI runtime that serves the HTTP routes. A ticket is single-use. A rollout or a
bounded watch may disconnect an otherwise healthy client, so reconnecting always obtains a fresh
ticket.

### Interactive simulated-price contract

The second WebSocket teaches bidirectional application messages. It is deliberately separate from
the Yahoo and MetaTable pipeline: its values are simulated, have no market symbol or currency, are
not persisted, and must never be described as real prices or financial evidence.

```text
/ws/random-walk
```

After the platform authenticates the connection, the API sends `random_walk.ready` with the
authenticated public viewer, resolved repository branch, interval, safety limit, and an initial
simulated price of `100.00`. The browser sends exactly one of these commands:

```json
{"action": "start"}
{"action": "stop"}
```

`start` produces `random_walk.started` followed by `random_walk.point` events every 500
milliseconds. Each point contains `sequence`, `simulated_price`, `change`, and `observed_at`, which
lets the same event list drive both a line graph and a table whose newest row is the latest value.
`stop` produces `random_walk.stopped` and a normal close. After 600 points—five minutes—the API
sends `random_walk.completed` and closes normally. Invalid or extra command fields produce
`random_walk.error` and close code `1003`.

The route has its own application subprotocol, `tutorial.random-walk.v1`. A client may offer it
after the two platform values; the API then accepts with it, the platform keeps that selection, and
the browser's `socket.protocol` is `tutorial.random-walk.v1`. Without the offer the API selects
none and the socket reports the platform's `mainsequence.ws-bridge.v1`. The event stream is the
same either way.

The API release declares `timeout_seconds: 600`, the platform maximum, because the platform ends a
connection when the release's request timeout elapses. The 300-second default would cut the
five-minute stream at its last point; with 600 seconds, `random_walk.completed` arrives. A
connection still ends when that timeout elapses or a deployment replaces the runtime, so clients
reconnect with a new ticket.

The route accepts no seed, symbol, user UID, branch UID, Environment UID, ticket, or credential in
an application message. Stopping closes the connection; starting again requires a new one-time
platform ticket because tickets cannot be replayed. This bounded demonstration is not a market
feed, scheduling mechanism, storage layer, or general event bus.

The coordinator serializes starts inside one API process and rechecks active remote runs before
and after an ambiguous start response. Because the current public start operation exposes no
idempotency key or atomic `run-if-idle` contract, the tutorial does not claim distributed
exactly-once behavior across several API replicas. A backend conflict followed by an observable
active JobRun is treated as `already_running`; the non-idempotent start request is never retried.
Since SDK 9.0.6 the shared SDK transport also sends it only once: it never replays a POST, PUT,
PATCH or DELETE after a timeout, connection failure or server error. Earlier SDK releases could
replay the start inside the transport, below the tutorial's own code.

In plain local Uvicorn, no authenticated deployed CodeRepositoryBranch context exists. Stale or empty
data therefore reports `unavailable` and tells the learner to run
`scripts/market_pipeline_launcher.py` locally. Local code never invents a branch or activates a
runtime environment from request input.

### Request identity

The application verifies who is calling; the platform supplies the proof.
`api/tutorial_api/main.py` calls `mainsequence.server.fastapi.install_request_identity(app)`
exactly once, where it creates the app, and every route that needs the caller reads it with
`User.get_logged_user()` (SDK `9.0.6`). The SDK, not route code, chooses the mode from
the deployment's environment:

- a released service runs in `assertion` mode. The public gateway validates the FastAPI release
  credential, Main Sequence signs a caller assertion for the exact release and Environment (EdDSA, at
  most five minutes, no username), and the SDK verifies it against the trusted issuer and public
  keys that the deployment projects. A UID header is not proof and is never a fallback;
- without deployment markers the API runs in `local` mode and validates the request's own
  `Authorization: Bearer` token against `MAINSEQUENCE_ENDPOINT/api/v1/users/me/`; an
  `X-User-UID` that names someone else is rejected. A deployment cannot select local mode;
- WebSockets keep the gateway's ticket and identity-header contract, and the human stays bound
  for the life of the connection.

Missing or invalid proof is `401` and unavailable verification is `503`, both before route code
runs; a WebSocket without a valid identity is closed with `1008`. Neither the API's own SDK session
nor an identity header ever stands in for the caller. Every route except an `OPTIONS` preflight
requires a caller, including `/health`, discovery, `/docs`, and `/openapi.json`, because the
workflow declares no `public_ingress`. Before serving, the platform launcher requires
`app.state.mainsequence_request_identity` to declare `installed`, the mode the deployment expects,
and a `public_ingress` equal to the deployment's `FASTAPI_PUBLIC_INGRESS`; it refuses the app
otherwise. Route code does not parse identity headers or implement login, and the tutorial never
uses a numeric `user_id`.

The local direct-debug flow uses no declared secrets and allows only the documented local Command
Center development origins. The CORS middleware wraps request identity, so the browser can read the
API's answer, and that answer is `401`: Debug Direct sends no credential, and the scope boundaries
exclude authentication tokens in browsers. Command Center therefore executes the query operations
through Backend Proxy against the released API. The API process uses its own CodeRepository SDK
context for governed reads; that session never stands in for the caller. Browser code never
receives `.env`, an SDK token, or Command Center-managed secret.

The `mainsequence_sdk_tutorial__user_profile` MetaTable stores only application-owned fields:
`experience_level`, `preferred_symbol`, `preferred_metric`, and `updated_at`, keyed by the public
`user_uid`. It does not copy email, organization, permissions, account profile, release owner, or
runtime identity. The application behavior is exact:

- `GET /me/` derives the UID from `User.get_logged_user()` and returns documented defaults when no
  row exists; reading does not create data;
- `PUT /me/profile` accepts the three preference fields and rejects `user_uid` as an extra field;
- the write is an idempotent upsert whose key always comes from the verified caller's UID;
- both operations compile SQL against the table's resolved physical binding and actual dialect,
  with an explicit DataSource UID and a predicate on the authenticated user's UUID. A caller cannot select another
  user's row through request input;
- the response shows how preferred symbol, metric, and explanation level customize an application.

The personalization routes live on the same FastAPI application as the market routes, behind the
same request identity. Plain local Uvicorn is a contract/data development check: it shows that the
application resolves its caller from a Bearer token and scopes preferences to that caller, not that
the released transport works. This is an application-personalization lesson, not an
authentication tutorial.

`deploymentContext` is a tutorial diagnostic, not a Command Center query operation. Git repository
identity, attached branch, and exact commit resolve one registered CodeRepositoryBranch through the SDK;
that CodeRepositoryBranch owns the Organization Environment. The route returns the logical CodeRepository UID,
exact CodeRepositoryBranch UID and repository branch, Git provenance, and the derived Environment UID,
name, production role, required branch, and resolution status. Displaying these public identities
teaches the ownership chain; it does not turn them into authorization or selection inputs. The
route accepts no branch or Environment selector. A process outside a registered Git worktree
returns `local-unassigned`, an unregistered branch returns `git-unregistered`, and a branch without
an Environment reports `unavailable` instead of silently inventing context.

The tutorial presents `/me/` and `/deployment-context` side by side because they answer different
questions. `/me/` answers “Who is making this request?” while `/deployment-context` answers “Which
operational partition is serving it?” Human identity never selects data scope. CodeRepositoryBranch and
Environment identity never replace per-user authorization.

### Command Center contract pins

Before a Command Center contract pin is changed, the maintenance run must:

1. record the exact new Git commit;
2. refresh the vendored manifest, schemas, and indexed fixtures together;
3. compile the selected schemas with JSON Schema draft 2020-12;
4. accept every selected valid fixture and reject every selected invalid fixture;
5. validate the tutorial's discovery and all response bodies;
6. execute the Backend Proxy flow against a released API in the actual Command Center frontend.

## Consumer contract

FastAPI is the public consumer boundary over the published market tables and the application-owned
profile MetaTable.

- The terminal inspection script may read published tables through `TimeIndexTableRef`.
- FastAPI reads published tables through the shared consumer module.
- Command Center calls FastAPI through Adapter From API.
- Other authorized clients call the same FastAPI routes and must not import the tutorial's table
  models or `TimeIndexTableRef`.
- The personalization routes use the authenticated UID to read or upsert only one application
  profile; they do not expose the profile table as an arbitrary query surface.

This shape is intentional. It demonstrates that clients can share one stable API contract without
duplicating database access or analytics.

## Branch environments and automatic delivery contract

The learner-facing promise must be explained before the implementation details:

- this is one product with two safe working areas, not two unrelated CodeRepositories;
- `main` participates in the production Environment and `development` participates in the preview
  Environment;
- Main Sequence chooses the area from the exact Git branch, so the learner never enters an
  Environment UID;
- both areas may use the same table names while keeping their rows separate only when distinct
  MetaTables DataSources have been configured and verified;
- the API follows pushed code updates automatically on both branches, after the branch's
  migration Job has brought its hosted tables to the matching revision;
- each branch workflow owns one daily market-pipeline Job so its separate tables remain current;
- a DeploymentRun is the human-readable receipt proving what was deployed and whether it worked.

Technical names may follow those explanations. `main` and `development` are CodeRepositoryBranches of the
same CodeRepository. The backend assigns each branch to its exact compatible Organization Environment.
The Environment is Organization-owned and may contain compatible same-named branches from other
CodeRepositories; it is not owned by this tutorial branch. Jobs, images, releases, the CodeRepository Coding
Agent, and deployment history remain branch-owned. MetaTables are independently DataSource-owned;
Git branch identity is not their storage selector. Creating a branch does not copy tables, history, Jobs, releases, Secrets, Constants, or
data from `main`.

The tutorial configures every declared application release for automatic deployment:

| Resource | Branches used in the tutorial | Automatic deployment |
|---|---|---|
| FastAPI | `main` and `development` | Enabled for every pushed commit on each branch-owned release, after migration and market population succeed |

The branch-owned deployment policy is maintained as code in the direct workflow file
`.mainsequence/workflows/tutorial-releases.yaml`, not as a sequence of ad hoc release commands.
Both branch versions declare one FastAPI release with `automatic_deployment: true`,
`automatic_redeployment.enabled: true`, and `tag_regex: null`. The repository-relative
`source_path` identifies the application entrypoint; the backend resolves its branch-owned indexed
resource and builds the image for the exact pushed commit. Generated resource, release,
image, and deployment UIDs are backend results and never version-controlled inputs.

The same file declares the migration Job `tutorial-migration-job` and an `execution` graph that
orders one push: `image` prepares the FastAPI image and `migrate` runs the migration Job from it.
`market_image` needs `migrate`; `populate_market` uses that image and needs `market_image`.
`deploy_api` needs `populate_market`. The Harness Agent has its own `agent_image` step, and
`deploy_agent` needs `deploy_api` and `agent_image`, because a deploy step must use its own
resource's image. The backend admits the connected graph only when every member's policy admits
the push, so the migration Job declares the same `automatic_redeployment` policy (`enabled: true`,
`tag_regex: null`) as the market Job and two releases it gates. No resource is outside this graph.
The daily and API-triggered updates reuse the same market Job. Resource keys and the workflow path are durable identities:
the backend binds Jobs and releases by file path plus key, so neither is renamed or moved. A
rename or move deletes the old target and creates a new one with a new UID and URL; only the
branch's Harness Agent keeps its Agent and release while any workflow file declares it. The one
approved exception changed the API key from `tutorial-fastapi-release` to `tutorial_api`: the
key is the Tutorial Helper's MCP tool prefix and must match `^[a-z][a-z0-9_]{0,39}$`. That push
re-creates the API release with a new UID, URL and workload User; the namespace's owner must
grant the new workload User its table roles, and consumers name the API by repository and key.

The requested acceptance guarantee is stricter than graph completion: the market Job's build
and promotion must wait for successful migration, including schedule/API access to the candidate.
Current platform `prepare_image.needs` gates readiness only; shared image preparation may happen
earlier. Do not claim that adding this edge enforces physical build ordering. This guarantee is
pending backend support and live evidence; source tests and YAML validation cannot satisfy it.

Workflow API 3.0.0 access is declared at resource level, beside `key`, `kind` and `spec`, and
each entry names the smallest policy the code needs. The pipeline and migration workload Users
hold `reader` on their own branch and on the exact `MetaTables` repository branch in their
Environment. The API holds those plus `runner` on `tutorial-market-pipeline-job`, selected by
same-file key: `SDKMarketRefreshGateway` only lists the Job (`Job.filter`) and its runs
(`JobRun.filter`) and starts a run (`run_job`), and never changes or deletes the Job, which would
take `editor`. The helper holds `reader` on its own branch and `user` on `tutorial_api`, enough to
call the API's MCP endpoint without reading its logs. These are workload permissions, not the
human caller captured by installed request identity. MetaTables service access and active
DataSource/table-operation permission remain separate checks. The resolved pusher must be able
to grant every declared entry; `declared_access_not_granted` blocks application/deployment and
its named reasons must be recorded, not worked around with broader grants.

Both releases explicitly set `min_scale: 0`, preserving an economical scale-to-zero default. The
API also sets `timeout_seconds: 600`, so one WebSocket connection may last up to ten minutes.
API `public_ingress: []` keeps every business route private. Admission after wake-up, release
activation and data freshness are distinct live gates. Clients use the backend's matching opaque
runtime URL/credential only after `can_request`, with bounded backend-directed waits. Choosing
`min_scale: 1` is an explicit ongoing-cost decision, not a readiness or authorization fix.

The helper's ordinary A2A model credential comes from the AgentSession creator; its branch
`reader` policy is not a provider-credential share. A future workload-owned model-calling feature
must name the actually configured provider credential, explain owner billing and the trust placed
in later code publishers, and verify the share before deployment. Do not add speculative
credential shares to the current documentation helper.

On 2026-10-06 these declaration and documentation changes were designed against the authenticated
platform's current MCP deployment guidance. That guidance's older request-state identity example
does not supersede the SDK request-identity contract above. Declaration validation and live
cleanup evidence are recorded separately from hosted deployment acceptance; this teardown task
does not publish or redeploy the proposed changes.

That one FastAPI resource contains the tutorial's HTTP and both WebSocket routes. WebSocket support is a
standard runtime capability, not another release kind or workflow option. The workflow must not add
a second release, `websocket_enabled`, Uvicorn settings, gateway settings, ticket configuration, or
a WebSocket-specific deployment. One successful FastAPI DeploymentRun promotes both transports
atomically behind the same stable release URL.

Each automatically managed FastAPI declaration also records the browser origins permitted to
call it: `https://*.site-dev.main-sequence.app` and
`https://*.site.main-sequence.app`. The backend validates those one-label wildcards, persists the
policy on the durable release, and supplies the reserved `FASTAPI_CORS_ALLOW_ORIGINS` launcher
setting on deployment. The same policy governs browser HTTP requests and WebSocket Origins. It
admits every development and production static-site UID hostname, and it does not replace the
FastAPI Bearer token or the one-time WebSocket ticket.
CodeRepository workflow `env_vars` must never reproduce that reserved setting.

Before either branch version is committed, the maintainer or CodeRepository coding agent retrieves the
current template from that exact CodeRepositoryBranch's `workflow-template` endpoint and sends the
proposed path and content to its `validate-workflow` endpoint. Only a valid direct `.yaml` or
`.yml` child is committed. Repository processing owns application and records the result. A
declaration owns its target: a push of the
branch head that no longer declares a release or Job, because its declaration or file was removed
or a `scope` excludes the branch's Environment, deletes it after the push's own declarations are
applied, and the repository-event result lists it under `deletions`. An invalid file deletes
nothing. A successful Git push alone does not prove deployment success.

Automatic deployment means repository-driven source promotion for one durable release. It does not
deploy an environment and does not copy environment state. Runtime release creation resolves or
builds the current branch image. A later repository event performs the automatic rotation:

1. the maintainer commits the tested change and runs `git push` on that branch;
2. Git notifies Main Sequence about that exact pushed commit;
3. the signed repository event synchronizes the exact full commit SHA and discovered resources;
4. the backend sees `tag_regex: null`, so every pushed commit is eligible for each declared
   target on that branch;
5. it builds or reuses the matching image and runs the migration Job from it;
6. after that JobRun succeeds, it records a DeploymentRun with source `repository_event`
   before rotating each release.

Publishing is that plain `git push`. Since SDK 9.0.5, `mainsequence code-repository sync` only
refreshes dependency files after a dependency change: it runs `uv lock`, `uv sync`, and
`uv export --locked --no-dev --no-hashes` into `requirements.txt`. It sends nothing to the
platform and never changes the version, commits, tags, or pushes. Versions belong to the
repository, and the workflow files decide what each push deploys.

The tutorial intentionally selects every-commit behavior instead of tag-gated promotion. A
release-create response with `automatic_deployment=true` proves configuration only; the
exact-commit DeploymentRun and changed live response prove an automatic rotation.

The learner calls the main FastAPI URL and then the development FastAPI URL. The returned experience
label changes from `PRODUCTION` to `DEVELOPMENT PREVIEW`, while the logical CodeRepository UID remains
the same. This isolates the lesson: two branch-owned APIs, two derived environments, and
branch-scoped automation.

The learner tutorial must not lead with phrases such as “tag policy,” “signed
repository event,” “exact full commit SHA,” or “automatic rotation.” When those phrases are needed
for verification, introduce them after the plain-language sequence and immediately explain:

| Technical phrase | Required beginner explanation |
|---|---|
| Tag policy | The workflow's rule for which pushes deploy; `tag_regex: null` means every push |
| Repository event | Git notified Main Sequence that a saved version changed |
| Exact commit SHA | The unique identity of the saved code |
| Automatic rotation | The existing API release moved to that saved code |
| DeploymentRun | The receipt for one deployment attempt |

## Beginner content contract

Every checkpoint answers these questions in order:

1. What are we trying to accomplish?
2. Why does it matter?
3. What new concept is being introduced?
4. What exact action should the learner take?
5. What result should appear?
6. What does that result mean?
7. What should the learner check if it fails?
8. How does it connect to the next checkpoint?

New finance terms must be defined in ordinary language before formulas. New platform terms must be
defined before commands. Commands that change Git, backend data, sharing, images, Jobs, or releases
must identify that side effect before execution.

The tutorial may not assume that a learner understands SQLAlchemy, Alembic, JSON Schema, CORS,
annualization, source adjustment, image provenance, or connection transport. It introduces only the
portion required for the product and links advanced detail outside the required flow.

## Checkpoint coverage matrix

| Checkpoint | Required concept | Required evidence |
|---|---|---|
| 0 | CodeRepository-local agent skills and ownership boundaries | SDK version equals sentinel pin; learner can explain what skills do and do not do |
| 1 | Canonical CodeRepository, CodeRepositoryBranch, environment derivation, authentication, Git state | Exact CodeRepository UID/branch and known working-tree state |
| 2 | One connected architecture and deterministic repository checks | Local code checks pass; all referenced files and fixture provenance exist, but this is not live evaluation evidence |
| 3 | MetaTables and migration lifecycle | Revision `0003`, four current identifiers, repeatable instrument seed |
| 4 | Source and transformation TimeIndexTableUpdater dependency graph | Live bars, complete-window metrics, safe second run |
| 5 | Governed read and sharing | TimeIndexTableRef rows plus temporary grant/add/remove evidence |
| 6 | FastAPI HTTP and WebSocket surfaces, exact Command Center contracts, request identity, runtime Environment context, per-user preferences, and API-driven refresh | Health, discovery, bars, metrics, latest; automatic refresh metadata; explicit refresh/status; documented JobRun and simulated-price WebSocket events; identity-derived profile read/update; resolved context with no selector; schema validation |
| 7 | Command Center connection | Local Debug Direct receives the API's `401`; after release, Backend Proxy in the actual frontend discovers and executes all three query operations |
| 8 | Revision, image, deployment migration Job, scheduled/on-demand JobRun, release policy, and live WebSocket transport | One commit across image, migration JobRun, successful API-triggered run, resources, and the single FastAPI release; the migration JobRun succeeded before both deployments; authenticated JobRun watch plus simulated start/point/stop cycles; automatic delivery enabled |
| 9 | Two CodeRepositoryBranches, explicit separate MetaTables connections, automatic API rotation, safe repeat | Same CodeRepository UID; different branch and Environment UIDs; verified distinct DataSources before profile/market isolation claims; branch-owned WebSocket observations; repository-event DeploymentRun; visible experience change |
| 10 | CodeRepository-backed agent, source card, CodeRepository skill, shared lookup service, CLI, and the tutorial API's MCP tools | CLI and the three strict MCP documentation tools return equivalent canonical evidence; the hosted runtime lists the `tutorial_api` tools, skill `read`, Task controls, and checkpoint 11's two personal-news tools, with no loading errors; deployed helper answers through semantic tool calls without claiming documentation is live state |

## Verification gates

### Gate A — repository preflight, not platform evidence

- `uv run pytest`
- `uv run ruff check .`
- `uv run --group docs mkdocs build --strict`
- `git diff --check`

Gate A prevents broken source from entering the live run. It cannot pass the tutorial evaluation
without Gates B through F, all of which require the configured backend or deployed surfaces.

### Gate B — live source and platform data

- authenticated canonical CodeRepository context;
- migration at current head, applied locally with `--local` and in hosted runtimes only by the
  deployment migration Job;
- live Yahoo request succeeds or is classified as an external-source blocker;
- the asset, market-bar, market-metric, and user-profile MetaTables resolve in the intended API
  and DataSource, with active finalized bindings;
- the two market tables contain expected real rows;
- transformation output agrees with independently recomputed sample values;
- repeat run adds no duplicate grain.

### Gate C — consumer integration

- local FastAPI routes answer and validate against the pinned bundle;
- fresh market queries create no JobRun, while empty or stale queries expose refresh metadata and
  start or reuse the branch Job as designed;
- explicit refresh and status calls work through generated OpenAPI without caller-supplied
  infrastructure identifiers;
- the WebSocket route is deliberately absent from OpenAPI, accepts only a public JobRun UID owned by
  the runtime branch's tutorial Job, and emits the documented application events;
- the simulated-price WebSocket is also absent from OpenAPI, accepts only strict start/stop commands,
  emits chart-and-table points, and enforces its bounded close behavior;
- route tests run through the installed request identity: the app installs it exactly once,
  its declaration matches what the launcher requires in local and released modes, released routes
  accept only a valid signed caller assertion and local routes only a Bearer token the platform
  validates, every HTTP route answers `401` without proof, identity headers never replace or
  rename the caller, WebSockets keep the gateway identity contract, and route code parses no
  credential;
- the personalization area resolves the verified caller, returns defaults without writing,
  persists a valid preference update, rejects caller-supplied `user_uid`, and reloads the saved row;
- `/deployment-context` resolves the current CodeRepositoryBranch from Git, derives the Environment from
  that branch, and exposes no selector;
- Command Center Debug Direct against the local API receives the API's `401` instead of data.

### Gate D — versioned operation

- before the push, each branch Environment's MetaTables API is compatible with the locked
  `0.1.51` client, its system migrations are current, and the tutorial namespace's owner, each
  workload's table role and the physical migration access have been verified;
- pushed commit, image source, Job, JobRun, CodeRepository resources, and releases all match;
- the workflow run for that commit shows the `migrate` step's JobRun succeeded, logged revision
  `0003` for the intended DataSource, and finished before the `deploy_api` and `deploy_agent`
  steps started;
- JobRun reaches a successful terminal state with inspected sanitized logs;
- an API-triggered JobRun populates or refreshes the two updaters, and a following query creates
  no new run: it is either `fresh/not_needed` or, across a closed-market gap,
  `stale/recently_succeeded`;
- released API discovery and responses still validate;
- the released API answers `401` to a request without a caller, `/me/` names the authenticated
  human with a null username, and Command Center Backend Proxy discovers and executes each query
  operation in the real frontend;
- the stable FastAPI release completes one authenticated WebSocket ticket, upgrade, message, and
  close cycle for the API-triggered JobRun; local ASGI tests or a successful DeploymentRun alone do
  not satisfy this live proof;
- the same release completes a separate authenticated `/ws/random-walk` ticket, ready/start/point/
  stop/normal-close cycle, and the consumer renders both a graph and a recent-price table;
- a replayed one-time ticket and an Origin outside the persisted policy are rejected;
- main and development FastAPI releases each report `automatic_deployment=true`;
- neither branch retains an undeclared application release;
- both branch versions of `.mainsequence/workflows/tutorial-releases.yaml` pass the live backend
  validator and the repository event records successful workflow application;
- a later push records a successful migration JobRun and then a successful DeploymentRun with
  source `repository_event` and the expected exact commit for the FastAPI release declared on
  that branch;
- the two API URLs display the same logical CodeRepository UID but distinct CodeRepositoryBranch and Organization
  Environment identities without accepting an Environment selector;
- the same authenticated human can save different application preferences in main and development,
  and refreshing development market data does not modify production rows;
- main and development WebSockets each report their own repository branch and cannot observe a
  JobRun owned by the other branch.
- the final maintenance acceptance includes one journaled full teardown and cold rebuild for each
  canonical branch; partial rebuild evidence alone does not satisfy this final proof.

### Gate E — beginner evaluation

- a beginner can state the product outcome before running it;
- each result is interpreted rather than merely shown;
- likely failures have bounded recovery guidance;
- terms and transitions are understandable without access to internal systems;
- no wording implies that liveness proves data access or that volatility predicts returns.

### Gate F — Harness Agent surface

- the source card parses and references only existing CodeRepository-owned skills;
- every advertised capability is supported by the tutorial-guidance skill, shared lookup service,
  lookup CLI, and the tutorial API's MCP catalogue;
- checkpoint listing is contiguous from 0 through 11;
- CLI `show` and MCP `tutorial_get_checkpoint` return the complete requested checkpoint, while CLI
  `search` and MCP `tutorial_search` return bounded source excerpts with equivalent structured
  fields;
- retrieval remains read-only and does not import platform clients or inspect credentials;
- `api/tutorial_api/main.py` installs `install_mcp` after request identity, and `tools/list`
  returns exactly `tutorial_list_checkpoints`, `tutorial_get_checkpoint`, `tutorial_search`,
  `get_access_context`, and `get_market_snapshot`, all read-only with strict input schemas;
- `.tau/extensions/tutorial_tools/extension.py` imports shared application logic by package name,
  never mutates `sys.path`, registers nothing in a hosted runtime, and in a local Tau session
  registers exactly the three documentation tools with strict schemas and parallel execution;
- `pyproject.toml` and `uv.lock` contain the resolved `ms-tau-sdk` distribution,
  `.agents/skills/ms_tau_sdk/PINNED_FROM.txt` records that same version, and `api/tau/main.py`
  exposes `ms_tau_sdk.create_app`;
- the first push indexes that Tau entrypoint for the exact branch;
- the branch workflow passes live validation at API `3.0.0`, declares exactly one
  UID-free `harness_agent` with `source_path`, `llm_provider`, `llm_model`, and `llm_thinking`, and
  enables automatic deployment;
- that Agent declares `acts_for_requester: true`, `mcp_applications: [{resource: tutorial_api}]`,
  the `user` policy on `tutorial_api`, and both `TAU_EXCLUDE_*` variables, and the API declares
  `mcp_enabled: true`; the released API advertises its MCP connection;
- repository processing successfully applies that declaration and its resulting agent deployment
  run reaches a successful terminal state for the expected commit;
- a later push creates and activates a new Harness Agent release revision whose commit equals
  that later Git commit, after its migration and market-population JobRuns and API deployment succeeded;
- the deployed runtime Agent Card reflects the repository source skill while adding only
  runtime-owned interfaces, security, and capabilities;
- runtime diagnostics report extensions enabled, two loaded repository extensions, exactly two
  project tools (the personal-news pair; `tutorial_tools` registers none when hosted), zero
  extension errors, and a recorded deterministic tool-catalog digest; the effective catalogue adds
  `tutorial_api__list_tools`, `tutorial_api__call_tool`, the skill-scoped `read`, and the A2A Task
  controls, and `tutorial_api__list_tools` returns the five-tool catalogue;
- one fresh branch-owned AgentSession is the shared conversation context for the branch's
  representative learner questions;
- each question uses direct A2A session communication and returns a direct, non-empty answer from
  the relevant retrieved checkpoint, with semantic `tutorial_api__call_tool` evidence naming a
  `tutorial_*` tool rather than a generic shell command; caller-managed asynchronous task
  handles, task polling, and task
  completion alone are not accepted as answer evidence, even if the runtime keeps internal durable
  execution records;
- invalid negative checkpoint numbers, empty search queries, out-of-range limits, and additional
  input fields are rejected;
- the helper clearly distinguishes documented behavior, the tutorial API answering now, and
  release or DeploymentRun state that its tools cannot observe;
- a learner's request for current branch deployment state authorizes the helper's own live check:
  a `get_access_context` call whose result names the answering branch, reported with the time of
  inspection. The helper says that release and DeploymentRun state are outside its tools, never
  guesses them, never asks the learner to paste discoverable UIDs, never constructs a runtime
  hostname, and never substitutes a local URL for the deployed service.
- a session with platform access that inspects a branch-owned release or DeploymentRun first
  resolves the current CodeRepositoryBranch and uses its exact UID as the filter; same-named
  resources from another branch, Organization-wide ordering, and the first search result are
  never accepted as branch identity.
- a live-state answer reports what was observed at the time of inspection. A generic
  explanation, a guess such as "likely", or skipping the live check the helper can perform fails
  this gate.

## Personal briefing contract — development checkpoint 11

The single learner path now ends with a personal market briefing. The application's MCP catalogue
on authenticated `POST /mcp` provides `get_access_context` and `get_market_snapshot` beside the
three documentation tools, which keep their lookup-only semantics. Two native TAU tools
(`tutorial_news_connection`, `tutorial_personal_news`) handle the person's news connection. In a
hosted session, extension diagnostics report two loaded project extensions and exactly these two
project tools, because `tutorial_tools` registers nothing there, plus the registered application's
`tutorial_api__list_tools`/`tutorial_api__call_tool` wrappers.

The personal-news pair is the one exception to the rule that the Helper uses only its API's MCP
tools. It cannot move into the API: a requester-bound call tells the API who the person is, but
the SDK gives the API no way to read that person's Secret with their delegation
(`reads_as_caller()` refuses requester-bound calls), and the API's own workload has no grant on
personal Secrets. Only the Agent's turn holds the delegation that `platform_client` uses.

The existing single workflow declares `tutorial_api` with `mcp_enabled`, and the Helper with
admin-approved `acts_for_requester` and a same-file `mcp_applications` reference. Agent deployment
depends on API deployment and its own prepared image; API deployment remains migration-gated.
The approved change from `tutorial-fastapi-release` to `tutorial_api` is a real release-binding
migration, not a cosmetic name edit: resolve the replacement development release and update the
Vite consumer before publishing it. Subsequent changes keep that key stable.

Authorization has three distinct boundaries:

1. The platform authenticates the person using the Vite form. The host/Node proxy keeps platform
   credentials out of page code. The application derives the Environment from the tutorial branch,
   reads only exact Secret metadata, and submits a create or value-only rotation on user action.
2. The API verifies its caller and optional requester. All admitted callers may read the same
   published tutorial measurements through these tools; there are no MCP mutations or Secret
   operations. The API does not forward a requester assertion to the platform.
3. The TAU extension selects the Secret name from `current_requester().uid` and requires delegated
   platform access. Every Secret read uses the current person's ordinary permissions, never a
   model-supplied UID or workload fallback. The agent workload gets no personal-Secret grant.

The extension calls only Finnhub's fixed general-news endpoint, sends the key in a header, rejects
redirects, bounds time and response size, and returns only five article projections. It caches
nothing across turns. Errors, details and logs contain no values or raw response objects. External
headlines are untrusted data. The model receives business results; the trusted Python extension
and runtime operators can access credentials. This is not a sandbox or protection from malicious
repository code. Deployed general coding tools and the Main Sequence platform MCP are excluded
through the runtime settings, not by claiming that prompt instructions remove them.

Source checks and mocked transport tests are regression guards only. Hosted completion requires
real FastAPI MCP discovery, a correct caller/requester/branch projection, two ordinary people with
independent Secrets and fresh A2A sessions, a sourced briefing, and explicit denial/expiry and
missing/deleted/invalid-key cases. No ordinary user must gain another user's connection from
prompt input. Sharing and administrator access must be described accurately rather than assumed
away. Local TAU deliberately refuses required delegation; a local pass never proves this gate.

At introduction, development locks `mainsequence` 9.0.18.dev61 and `ms-tau-sdk` 2.0.7.dev42. Main
remains stable (9.0.18/2.0.6); its TAU version lacks the public `platform_client` needed here. Do
not backport the feature through private APIs or a dev dependency on main. Promote when compatible
stable artifacts exist, then re-resolve main's lock and repeat its hosted acceptance independently.
Development's candidate now pins `mainsequence` 9.0.31.dev75 and `ms-tau-sdk` 2.0.23.dev75. Stable
`ms-tau-sdk` 2.0.13 also exports `platform_client` and `current_requester`; promoting this exercise
to main remains a separate, reviewed change.

## Blockers and issue candidates

A maintenance finding is classified before escalation. It may be tutorial code, documentation,
external provider, environment/authentication, backend contract, SDK defect, Command Center SDK
contract, or frontend integration.

An SDK issue is created only after reproducing an SDK defect and excluding tutorial error, backend
mismatch, permission, environment, external-source, and consumer-contract causes. The candidate
records SDK version and commit, minimal reproduction, expected and actual behavior, sanitized logs,
affected checkpoint, beginner impact, acceptance criteria, duplicate-search fingerprint, and issue
URL. A blocked run resumes from its recorded checkpoint after the issue is resolved.

## Scope boundaries

The required learner path does not teach trading advice, production feed licensing, intraday data,
portfolio construction, forecasting, authentication tokens in browsers, raw backend payloads,
manual environment selection, advanced Alembic theory, destructive table cleanup, or alternative
frontend architectures. The Tutorial Helper does not add a generic platform-support surface,
autonomous mutations, or an environment-selection mechanism.

Destructive cleanup exists only in the maintainer-facing integration procedure. It is not a
learner checkpoint or a capability the Tutorial Helper may perform without separate explicit
maintenance authority.

Those subjects may be referenced after checkpoint 11. They must not become optional branches or
additional tutorials inside this one required learning path.
