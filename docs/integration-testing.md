# Tutorial integration testing and clean rebuilds

This page is for maintainers and coding agents. It is not part of the beginner's required path.
It defines how to inspect, partially reset, or completely rebuild the tutorial's live state without
reconstructing destructive operations from memory.

The repository owns this procedure because it owns the workflow declarations, migration provider,
canonical resource identities, integration runner, and acceptance expectations. An external
maintenance task may invoke the runner and retain its evidence, but it must not implement another
teardown algorithm.

## Verify two independent tutorial copies

Use two authorized **test** repositories on the same non-production Environment, each set
up as in checkpoint 1. Run the setup command without `--write` in both. Confirm distinct
namespaces, table identifiers, Job labels and Agent cards. Push only when authorized.
For each workflow, record the migration JobRun, the applied revision and the namespace's
owning branch. Check both sets of active tables on the same DataSource, including separate
Alembic registries. Verify each API refresh selects its own branch's Job. Neither copy
should need a grant from the other. The local SQLite regression proves physical isolation
only; it does not prove platform ownership. The reset commands below remain restricted to
the reference repository. Do not repoint them at a learner's copy.

## Verification levels

| Level | Purpose | Destructive | When to run |
|---|---|---:|---|
| Live inventory | Current branch identity and durable state | No | Start of every maintenance run |
| Partial teardown | Rebuild only a failed component | Yes | While diagnosing or accepting a focused fix |
| Full branch teardown | Remove every tutorial-owned operational object in one branch | Yes | Before that branch's cold rebuild |
| Two-branch cold rebuild | Full teardown and acceptance for `development`, then `main` | Yes | Final maintenance completion gate |

Every evaluation starts by contacting the configured backend. Local code checks and ordinary CI
are not tutorial evaluation evidence and satisfy no live checkpoint.

For runtime refresh acceptance, call the released `POST /market/refresh` once, record its public
JobRun UID, read `GET /market/refresh/status`, and watch that exact run through the authenticated
WebSocket until a terminal event. Require `data_state: "unknown"` and a null observation time on
these control/status responses: they must not download market tables. Verify the separate market
query after completion and record its outcome independently. A successful start or status stream
is not a successful data-read gate. On an ambiguous POST timeout, inspect the branch-owned JobRuns
before any retry. Preserve branch isolation, authenticated caller checks, and active-run reuse.

Inventory has two explicit coverage scopes. The default `--scope full` contacts both Main Sequence
and the resolved MetaTables API. `--scope deployments` contacts Main Sequence only, so an
unavailable data service does not prevent removal of tutorial deployments. It records
`data_inventory_status: "not_checked"`; it never interprets an unavailable service as no tables.
The scope is part of the inventory hash and cannot change while a plan resumes. A deployment-only
inventory cannot authorize the `data`, `branch`, or `full` profile or pass rebuilt-tutorial
acceptance. Full teardown still requires live table inventory and its separate storage confirmations.

## SDK release channels

The two branches intentionally exercise different releases of the two platform/agent libraries:
`mainsequence` and `ms-tau-sdk`. `main` uses stable releases; `development` uses published
`.dev` releases. Both declare the same dependency names in `pyproject.toml`, each pinned to its
branch's exact version. The branch's `uv.toml` sets the resolver policy, while `uv.lock` and the
exported `requirements.txt` carry the complete environment deployed from that branch. The resolver
policy alone does not guarantee a development build: a stable release sorts after the `.dev`
releases of the same version, so an open range on `development` would resolve to it.

When refreshing `development`, pin each published, non-yanked development version explicitly in
`pyproject.toml` (for example `mainsequence[mcp]==VERSION.devN` and `ms-tau-sdk==VERSION.devN`).
For `main`, pin only stable releases and never carry the development pins or lockfile through a
merge. Then run `mainsequence code-repository sync --path .`, which runs `uv lock`, `uv sync`,
and `uv export --locked --no-dev --no-hashes` into `requirements.txt`; since SDK 9.0.5 it never
bumps the version, commits, tags, or pushes. Refresh the copied skills with
`uv run mainsequence code-repository update-agent-skills --path .`,
`uv run ms-tau skills sync --path .`, and `uv run metatables copy-metatables-skills --path .`,
and the platform skills with a signed-in
`uv run mainsequence code-repository update-platform-skills --path .`. The SDK and MetaTables
copies record the installed package's absolute `skills_path`; restore the package-relative
source (`agent_scaffold/skills`, `metatables/_client_skills`) before committing, because this
repository records no workstation path. Run `uv run pytest tests/test_sdk_release_channel.py`
before committing and pushing a dependency refresh on either branch. The check rejects a stable fallback on
`development`, a prerelease on `main`, or a mismatch between the lockfile, deployment
requirements, and all three skill pins. This is a source/release guard, not evidence that live platform
operations pass.

The third distribution, `mainsequence-metatable`, has its own version and copied skills. Check
its published dependency range before refreshing either branch. Main pins MetaTables `0.1.103`
with stable SDK `9.0.60` and Tau `3.0.10`. Move the MetaTables client and the SDK together:
`0.1.103` requires `mainsequence[mcp]>=9.0.58,<10`. Development records its own
compatible pair of development builds. Keep the newest compatible pair; never install stable on
development or override a package requirement. Each branch needs its own local and hosted
verification.

Use partial teardown while iterating. Before reporting the complete tutorial as passing, perform
one cold rebuild of both canonical branches.

## What the runner owns

### First verify the application locally

Start the packaged local MetaTables API from the tutorial checkout with
`metatables init --local` then `metatables serve --local`. In a second terminal, inspect
`metatables --local runtime status`, explicitly initialize a fresh catalog with
`metatables --local runtime initialize`, and confirm Local mode, SQLite and readiness.

Since `mainsequence-metatable` `0.1.19` a laptop runs one local API per storage directory. The
launcher publishes the API's address and private token in `server.json` in
`METATABLES_LOCAL_STORAGE_DIR` (default `~/.local/share/metatables`), and `--local` and
`configure_local_client()` read that file from any checkout. When an API is already running for
that directory, `serve --local` prints `MetaTables API already running` and exits. Commits and
branch switches need no API restart.

Then execute the repository-owned live routine:

```bash
uv run mainsequence-tutorial-data --local verify
```

This command contacts the running API and Yahoo; it does not mock the backend. It applies
the application-owned provider in the client, verifies active bindings, seeds twice, runs the
real source/measurement tree twice, independently recomputes sample measurements, reads/writes
the authenticated developer's local application preferences, and reapplies the migration head.
It requires unchanged table UIDs, source UID, rows and preferences after repetition.
Measurement comparisons allow an absolute difference of `1e-10` in fractional units,
matching the upload format's ten-decimal precision.
Existing preferences are preserved; a new developer receives a local default profile.
The command refuses hosted execution, and so does `mainsequence-tutorial-data migrate`. The
local runtime is one SQLite file and one API per laptop, shared by every checkout and branch, so a
separate checkout alone is not a fresh database. `METATABLES_LOCAL_STORAGE_DIR` decides which API
a `--local` command reaches, through the `server.json` in that directory. It also chooses the file
a new API opens, but only until the API saves a selection, which it does when a runtime is
initialized or a file is selected in Settings. The selection lives in
`.local/runtime-data-sources.json` next to the `configuration.yaml` the API started with, and the
API reopens that file on every restart, whatever the variable says.
For a fresh run, start a separate API: export `METATABLES_LOCAL_STORAGE_DIR` pointing at an empty
directory, and start the API with `--configuration` pointing at a copy of `configuration.yaml` in
another disposable directory and a free `--port`. Export the same variable in every terminal of the
run; a command without it reaches the developer's own API in the default directory. Selecting a
disposable SQLite file in Settings also gives a fresh database, but it changes the one API that
every checkout shares. Confirm the DataSource UID in `metatables --local runtime status` before
treating a run as fresh, and never remove the developer's existing database.

Confirm `verify` reports five concept names plus one version ledger on the same DataSource.
Check the scoped column search in checkpoint 3, then compare `table.relation` and `concept_name`
against the provider. On installed databases verify that old tables have been moved before
a hosted rollout; [the maintainer guide](maintainers.md#metatables-access) explains the stop condition.

Restart the owned API and read existing rows before seeding to verify persistence separately.
Record the exact tested client/API artifact or source snapshot: a passing unreleased checkout
does not verify the older published wheel. Only after this local gate passes should an authorized
task push the branch, whose deployment workflow migrates the hosted runtime with its migration
Job, and advance to deployed acceptance. Nobody migrates a hosted runtime by hand. Before that
push, confirm the matching hosted MetaTables API and its initialized runtime. The current lock
uses `0.1.103`, so that API must run `0.1.103` or later. Nobody creates the tutorial namespace
before a push and nobody grants the tutorial's workloads a role on it: the first migration
creates it, this branch owns it, and every workload of the branch holds `editor` through the
branch, rebuilt workloads included. Teardown preserves the namespace. See the
[learner setup](index.md#how-each-workload-gets-its-table-roles), the
[maintainer guide](maintainers.md#metatables-access) and the
[design contract](design-contract.md#application-migration-execution). A role listing does not
replace the exact-commit migration JobRun or active-table verification.

Before retrying a failed hosted migration, read its exact error and use
`metatables migrations current --provider mainsequence_sdk_tutorial.migrations:migration`
to inspect the applied revision without applying one. Namespace access and native
database permissions are separate checks. A SQL ownership refusal requires the
database operator's scoped recovery; do not delete catalog bindings, grant workload
admin access, or run a hosted upgrade from the maintainer's session to bypass it.

`mainsequence-tutorial-test` provides five current commands:

| Command | Side effect | Result |
|---|---:|---|
| `inventory` | None | Exact branch inventory and stable hash |
| `plan` | None | Deterministic exact-UID teardown plan |
| `teardown` | Deletes only confirmed plan targets | Resumable journal and post-teardown inventory |
| `verify` | Reads the live backend | Fresh durable rebuilt-inventory acceptance report |
| `status` | None | Last persisted run result |

The runner operates on the CodeRepositoryBranch resolved from the containing Git worktree. It does not
accept a CodeRepositoryBranch or Organization Environment selector. To test both branches, use a clean
checkout or worktree for each branch and run the same procedure independently. Table inventory
uses the independent MetaTables client. Platform resources retain branch/Environment ownership;
table records instead include their API endpoint and DataSource UID, never a fabricated branch
or Environment field. For the local data lesson, pass `--local` before the command, with the
initialized local API still running. Without that option, table operations use hosted discovery
in the caller's resolved Organization Environment. `METATABLES_API_URL` is only a local
loopback override, not a hosted endpoint selector. Same-named deployments in different
Environments are expected; ambiguity within one Environment blocks discovery.

The maintenance task still owns checks that require its external integrations: live MCP parity,
GitHub issue coordination, deployed Tau tool-catalog diagnostics, semantic `tutorial_api` tool
calls, direct A2A messages, browser execution, and editorial beginner review. The generated JSON makes those
checks smaller; it does not falsely replace them.

## Profiles

| Profile | Selected branch-owned state | Preserved state |
|---|---|---|
| `api` | Tutorial FastAPI release and its generated backing Job | Pipeline, agent, images, data |
| `undeclared-releases` | Any branch-owned release omitted from the current workflow | Declared API, pipeline, agent, images, data |
| `pipeline` | Scheduled market-pipeline Job | Releases, agent, images, data |
| `helper` / `briefing` | Only the selected role's release, generated Job and remaining durable identity | Other Agent, API, pipeline, shared images, data |
| `agent` | Both declared Harness Agent roles | API, pipeline, images, data |
| `deployments` | Releases, generated Jobs, pipeline Job, migration Job, Artifact check Job, helper, CodeRepository images | Migration provider tables and published data |
| `data` | Every provider-owned tutorial table in the confirmed MetaTables API/DataSource | Deployments and CodeRepository foundations |
| `branch` | Current branch platform state plus tables in the separately confirmed DataSource | CodeRepository, CodeRepositoryBranches, Environments, Git repository, immutable history |
| `full` | Alias of the complete current-branch operational reset | Same foundations as `branch` |

`data` derives its targets from `migration.metatable_models` plus the provider's Alembic registry.
This includes the immutable revision-0001 legacy table even though the learner no longer publishes
to it. Hard-coding only the four current learner tables would not prove migration from zero.

Main Sequence deletes a
workflow-bound release or Job on the push whose branch head no longer declares it.
`undeclared-releases` covers what that leaves behind: a release created outside the workflow, or
one whose deletion the repository-event result reports as `deletion_blocked`.

## Preserved foundations

Even a full teardown does not delete:

- the logical CodeRepository;
- either CodeRepositoryBranch;
- Organization Environments;
- repository association, branches, commits, or tags;
- public catalog images or provider credentials;
- immutable DeploymentRun or JobRun evidence;
- another CodeRepository's resources.

Deleting the CodeRepository itself is not a routine integration test. It requires separate explicit
authority and a separate recovery design.

## Safety gates

Inventory is read-only and may run from a dirty worktree. Teardown refuses unless all of these
conditions hold:

1. Git resolves the exact CodeRepository UID `6ef49578-7630-45a9-b968-5f00fb8f1ff9`.
2. The canonical repository is `github.com/mainsequence-projects/mainsequence-sdk-tutorial`.
3. The current branch is exact `main` or `development`.
4. Every platform target belongs to that resolved CodeRepositoryBranch and its backend-derived
   Environment. Every table belongs to the confirmed MetaTables API/DataSource and tutorial provider.
5. The worktree is clean.
6. No tutorial JobRun or DeploymentRun is active.
7. The operator confirms the exact backend origin, CodeRepository UID, and generated plan hash.
   Plans containing tables also require `--confirm-metatables-api` and
   `--confirm-data-source-uid` matching the inventory exactly.
8. Live inventory still matches the plan. A new UID invalidates the plan.

The runner never sends an Environment selector through CodeRepository code, never uses raw database or
Kubernetes deletion, never disables table deletion protection, and never retries an ambiguous
destructive call blindly. Since SDK 9.0.6 the SDK transport underneath it, which the MetaTables
client also uses, never replays a write request either; a resumed run first checks whether a
target whose delete failed still exists.

A data reset affects all consumers of the confirmed DataSource, not merely this Git branch.
Do not approve it when another branch or application still uses those tables. Use separate
DataSources for independent cold rebuilds; an endpoint on localhost does not prove Local mode.

## Create a read-only inventory

Use a dedicated ignored run directory. When a maintenance catalog owns the run, it may provide its
artifact directory instead.

```bash
RUN_DIR=.tutorial-runs/$(date -u +%Y%m%dT%H%M%SZ)-development

uv run --env-file .env mainsequence-tutorial-test inventory \
  --code-repository-root . \
  --output-dir "$RUN_DIR"
```

Inspect `inventory-before.json`. It contains only public resource identities and sanitized
configuration facts. It must never contain tokens, headers, runtime-access credentials, provider
credentials, or `.env` contents.

If MetaTables is unavailable and the immediate goal is deployment cleanup, take an explicitly
narrower inventory and plan:

```bash
uv run mainsequence-tutorial-test inventory \
  --scope deployments --code-repository-root . --output-dir "$RUN_DIR"
uv run mainsequence-tutorial-test plan \
  --inventory "$RUN_DIR/inventory-before.json" \
  --profile deployments --output-dir "$RUN_DIR"
```

Apply it with the same exact confirmations below. The runner restores its scope from the sealed
plan; there is no flag to widen it during deletion. Afterwards report deployments removed and
tables **not checked**, not "everything removed". When MetaTables recovers, take a new full
inventory in a new run directory and plan the remaining data reset.

Use the SDK's existing saved session. Loading `.env` is optional configuration, not a requirement
to put tokens in that file. If old credential lines override a usable saved session, the supported
`mainsequence refresh-token` command renews that session and removes those obsolete lines without
printing token values. A login or permission failure blocks live execution; do not bypass it.

The read-only live cleanup preflight exercises real backend discovery, snapshot serialization,
profile selection, partial-coverage rejection and rejection of an altered plan:

```bash
TUTORIAL_LIVE_TESTS=1 uv run pytest tests/live/test_teardown_inventory.py -m live
```

Run it separately in both checkouts. Without that opt-in it is skipped, never passed. It uses
neither mocked clients nor synthetic inventories. The subsequent confirmed teardown command is
the live destructive test of deletion and resume; the preflight alone does not prove those writes.
Inventory schema 7 seals coverage. Regenerate older inventories and plans before using this runner.

### Retiring the pre-schema PostgreSQL layout

For an explicitly authorized **data reset** only, add `--scope legacy-public` to
the inventory command when the old tables still live in `public`. This selects
the tutorial's prefixed names and requires exact agreement between the provider
and namespace in the active DataSource. Review each UID and its drop impact.
Only `--profile data` is permitted. The same confirmation, clean-tree and
active-run checks apply; the ledger is removed last. A reset destroys stored
preferences as well as market rows. It is not a migration or a way to preserve data.

After teardown, use the normal full inventory to verify the old bindings are
gone. Rebuild through the branch workflow. Verify the short names, ledger
and new rows before accepting the deployment. Never use legacy scope for
acceptance, mixed layouts or a new installation.

## Generate a dry-run plan

```bash
uv run mainsequence-tutorial-test plan \
  --inventory "$RUN_DIR/inventory-before.json" \
  --profile agent \
  --output-dir "$RUN_DIR"
```

The command prints every target in deletion order and the exact `plan_hash`. Review the plan before
authorizing deletion. A partial profile must not contain a resource from another component.

The planner deletes consumers before dependencies:

```text
ResourceRelease → generated Job → project image
pipeline Job, migration Job or Artifact check Job → project image
Harness Agent ResourceRelease → project image
dependent provider table → parent table → Alembic registry
```

Deletion of a ResourceRelease may remove its generated Job. The later Job action then records
`already_absent`; it does not treat the documented cascade as a failure.

Verify both Agent identities and their releases separately. See [role-only cleanup](#multiple-agent-inventory-and-role-only-cleanup).

Provider-owned MetaTables require the MetaTables client's explicit confirmed cascade-delete operation because
Alembic owns their schema lifecycle. The runner enables only the schema-management override for
the exact UID already present in the reviewed plan. It disables deletion of referencing MetaTables
and TimeIndexMetaTables, so the operation cannot expand beyond the plan; dependencies must already have been
removed in the order shown above. While a referencing table remains, the API refuses the drop with
`retained_referencing_table`. It also requires editor access to the dropped table, and the runner
never overrides ordinary deletion protection. To see the outcome before deleting anything, call
`MetaTable.get_impact(action="drop_table", ...)` on the table with the same three options; it
returns the same blockers the confirmed delete would.

## Apply or resume the exact plan

Copy values from the inventory and plan rather than retyping remembered UIDs:

```bash
uv run --env-file .env mainsequence-tutorial-test teardown \
  --code-repository-root . \
  --plan "$RUN_DIR/teardown-plan.json" \
  --output-dir "$RUN_DIR" \
  --confirm-code-repository-uid 6ef49578-7630-45a9-b968-5f00fb8f1ff9 \
  --confirm-backend-origin https://AUTHORIZED-NON-PRODUCTION-BACKEND \
  --confirm-plan-hash PLAN_HASH_FROM_THE_DRY_RUN \
  --apply
```

If the plan contains tables, append `--confirm-metatables-api API_ENDPOINT_FROM_INVENTORY`
and `--confirm-data-source-uid DATA_SOURCE_UID_FROM_INVENTORY`. The runner checks both before
any deletion, including before release deletion in a mixed full plan. A changed connection
invalidates table authorization. It never treats a table UID as branch ownership.

The runner records each completed deletion in `actions.jsonl` before continuing. If an action
fails, `run.json` becomes `blocked`. Diagnose the exact operation; do not generate another plan or
repeat earlier deletes merely to bypass it.

After the owner fix is available, run the same command with the same plan and run directory. The
runner verifies that completed targets remain absent and resumes from the first unfinished action.
A second execution after success is a safe no-op.

An action list is re-derived from the sealed inventory and selected profile before any deletion.
Rehashing a manually shortened or expanded action list does not authorize it. Deployment-only
cleanup retains every active-run, identity, clean-worktree, hash, ownership and confirmation gate.

## Rebuild through the canonical platform workflow

The integration runner does not reimplement publishing, repository-event processing, or backend
workflow parsing.
After a verified empty state:

1. validate the current branch workflow against its live backend template;
2. push the reviewed branch commit once with `git push`; `mainsequence code-repository sync`
   only refreshes dependency files and publishes nothing;
3. let the signed repository event apply the workflow;
4. follow the workflow run: the `migrate` step's JobRun must succeed and log revision `0003` for
   the intended MetaTables DataSource before `market_image` is admitted. Its `populate_market`
   JobRun must succeed before `deploy_api`; `deploy_agent` waits for that API. Verify that
   DataSource independently. The migration Job is the only hosted migration path; never apply
   the provider to a hosted runtime by hand;
5. observe the original durable DeploymentRuns to terminal state;
6. seed instruments twice and prove the second seed is stable;
7. inspect the workflow's initial market JobRun, then repeat through the API and prove no
   duplicate grain;
8. create a new read-only inventory for the exact pushed commit.

A `data` teardown removes the provider tables, including the Alembic registry, from the
confirmed DataSource. The next push recreates them: its `migrate` step applies the provider from
an empty history, populates the market tables, then deploys the API and both declared Agents.

For the requested strict build-after-migration acceptance, compare the migration's settled
success time with the market Job's image-build, promotion and schedule-enablement evidence.
Check an unsuccessful prerequisite too: no candidate promotion or scheduled/API run may bypass
it. The platform currently permits shared image preparation before step admission, so a valid
`market_image.needs: [migrate]` is not proof of this guarantee. Keep publishing blocked until
the backend supports and the live run proves it. Do not reinterpret a late step timestamp as
a late physical build.

Do not create a replacement DeploymentRun when the original durable run has an authorized
lease-aware recovery path. Do not claim deployment success from Git push alone.

## Verify rebuilt durable inventory

```bash
uv run --env-file .env mainsequence-tutorial-test verify \
  --code-repository-root . \
  --output-dir "$RUN_DIR/rebuilt"
```

`verify` always creates a new backend snapshot. It never accepts saved inventory JSON as input, so
a stale artifact cannot pass this gate. It records `inventory-live.json` and
`acceptance-live.json` together. The live inventory gate checks:

- exactly one FastAPI release and no undeclared release in either branch;
- exactly one scheduled pipeline Job;
- exactly one deployment-workflow migration Job that runs for every push;
- exactly one durable Agent and runtime release for each declared role key, Helper and briefing;
- automatic deployment policies and FastAPI browser origins;
- the pipeline Job plus the active project image use the pushed commit,
  while any images retained for revision history remain ready;
- the complete migration-provider table set exists with active finalized physical bindings in
  one verified MetaTables API/DataSource;
- no JobRun or DeploymentRun remains active.

This is only the durable-inventory portion of acceptance. The migration Job's exact-commit run is
proved by the workflow run's `migrate` step, not by inventory. The complete maintenance run must
still verify API behavior, real data and transformation values, identity/preferences, CORS, one
API-triggered JobRun, both authenticated WebSocket cycles, CLI/MCP semantic parity, the hosted
Helper's tool catalogue (`tutorial_api__list_tools`, `tutorial_api__call_tool`, skill `read`, Task
controls, with no personal-news tools), the briefing role's selected news extension,
the API's five read-only tools, and role-specific direct A2A questions with semantic tool evidence
on both branches.

## Verify the deployed market-refresh WebSocket

Resolve the matching site's actual origin from the static release's public_url; never infer it from the branch. Verify the delegated exchange and request a ticket with that origin.

First call the released branch API's `POST /market/refresh` operation and retain its public
`job_run_uid`. Then run the repository-owned live client from a clean checkout of that same branch:

```bash
uv run --env-file .env mainsequence-tutorial-watch-refresh <JOB_RUN_UID> \
  --origin <ORIGIN_FROM_STATIC_RELEASE_PUBLIC_URL> \
  --code-repository-root .
```

The command resolves the current Git CodeRepositoryBranch and requires exactly one branch-owned
FastAPI release. It asks the authenticated Main Sequence API for a fresh one-time ticket bound to
that release, exact Origin, and `/ws/market-refresh/<JOB_RUN_UID>` path. It consumes the returned
WebSocket URL and subprotocol as opaque connection values and never prints the ticket.

Passing evidence requires `connection.ready` first, the expected repository branch and JobRun UID
on every event, at least one terminal application event, and a normal completed connection cycle.
The route's event payload supplies the platform-authenticated viewer but contains no credential,
ticket, CodeRepositoryBranch UID, or Organization Environment UID. A successful DeploymentRun does
not satisfy this check because the shared gateway may still reject upgrades.

Repeat the command once per branch. Also verify the negative boundaries directly against the live
platform: a replay of the consumed ticket fails, a non-admitted Origin fails, and a JobRun UID from
the other tutorial branch is rejected. The command deliberately does not accept a release UID,
branch UID, Environment UID, user UID, or credential argument; those identities resolve through
the authenticated current branch and platform session.

## Verify the deployed interactive WebSocket

For each branch, request a second fresh ticket for the same FastAPI release and the exact
`/ws/random-walk` path. Passing live evidence is:

1. the upgrade succeeds from an admitted static-site Origin;
2. `random_walk.ready` names the authenticated viewer and expected repository branch;
3. the client sends `{"action": "start"}`;
4. the API sends `random_walk.started` and at least one `random_walk.point` whose sequence,
   simulated price, change, and timestamp can populate both a graph and a recent-values table;
5. the client sends `{"action": "stop"}`;
6. the API sends `random_walk.stopped` and closes normally.

Also prove that a replayed ticket fails and an invalid command closes with the documented error.
Do not treat local route tests as this live proof, and do not compare these simulated values with
the real Yahoo-backed MetaTables.

## Agent evaluation model

Use the same explicit model selection for every test that executes the Tutorial
Agents, whether Tau runs locally or the request goes to a deployed Agent on
`main` or `development`:

```text
provider: openai-codex
model: gpt-5.6-luna
thinking: medium
```

For local Tau, set `TAU_LOCAL_PROVIDER=openai-codex` and
`TAU_LOCAL_MODEL=gpt-5.6-luna`. For deployed A2A verification, create the
fresh branch-owned AgentSession with that same provider and model. Verify the
pair against the live provider catalog and record it in the run evidence. If it
is unavailable, stop that model-executing check; do not fall back to a provider
default or another model. Inventory, API, Job, WebSocket, data, and other checks
that do not execute an agent have no model selection.

## Two-branch completion sequence

For each branch, record declared-access application separately from runtime behavior. Verify the
API workload can run the named market Job and reach the MetaTables service, while the Tutorial
Helper has only its declared read-only branch and tutorial API access. Test a denied action against a designated
unshared test target in an authorized test Environment; never select an unrelated user's resource.
Record that target, the principal and the expected denial without leaking credentials. If there
is no authorized negative-test target, mark that check blocked rather than assuming least privilege.

Keep separate receipts for workflow validation/application, exact-commit image preparation,
migration JobRun, each release activation, runtime access after scale-to-zero, the first real-data
JobRun, HTTP caller/preferences operations, both WebSocket examples, and each branch's fresh A2A
session with semantic `tutorial_api__call_tool` calls naming `tutorial_*` tools. A successful deployment or inventory count does not
satisfy the other checks. Do not execute model calls merely to inspect or tear down deployments.

Use clean independent worktrees when practical:

1. Inventory and fully tear down `development`.
2. Rebuild and accept `development` at one exact commit.
3. Inventory and fully tear down `main`.
4. Rebuild and accept `main` at one exact commit.
5. Run the cross-branch isolation checks.
6. Record the Tau tool-catalog diagnostics and digest, confirm the released API advertises MCP,
   then run the direct A2A suite independently in one fresh session per branch and role and require
   semantic `tutorial_api__call_tool` calls naming `tutorial_*` tools.
7. Record Gates A through F and the cold-rebuild evidence.

Evidence from one branch never satisfies the other.

## Personal briefing acceptance (checkpoint 11)

First run the source checks (`pytest`, Ruff and strict MkDocs) and the Vite build, Vitest and
Playwright checks. `test_personal_news.py` tests data minimization, missing/denied/deleted keys,
invalid delegation, cancellation, redirects, provider errors and oversized/reflected results.
`test_tutorial_mcp.py` exercises the actual ASGI MCP mount/lifespan and local authentication with a
test platform. These are code checks, never live integration receipts.

For the real hosted run, independently in each branch's Environment:

1. Validate the exact workflow with Main Sequence, including declared access and the MCP application
   reference. Confirm the Environment's compatible MetaTables API before pushing. An authorized
   admin's push must apply requester delegation. Record the immutable commit and ordered migration,
   API, and both Agent deployment receipts; a `valid: true` response alone deploys nothing.
2. Resolve the replacement `tutorial_api` release after the approved key migration. Require one
   branch-matched FastAPI release, active MCP metadata, and working direct authenticated MCP
   discovery. Verify that each site resolves `tutorial_api` in its own Environment. Confirm the
   embedded site shows the Secret name for the authenticated viewer, has no credential input
   and makes no Secret requests. The displayed name is not a connection check.
3. In a fresh briefing Agent A2A session, inspect the effective catalogue: only the selected
   `personal_briefing` extension and its two native tools, the approved
   `tutorial_api__list_tools`/`tutorial_api__call_tool` wrappers, scoped skill read and protocol
   controls, with no general coding tools. The API separately advertises five read-only tools.
   Verify the Helper separately: it selects `tutorial_tools`, which adds no native tools in
   hosted mode, and has no personal-news pair.
   Call the application catalog, access-context and snapshot tools. Confirm caller and requester
   are distinct where delegated and the branch/Environment matches this session. Check missing
   authentication, disallowed Origin, unsupported symbol, and missing/stale market data separately.
4. Use two authorized ordinary test users, not two admin sessions. Start with no personal news
   connection. Confirm the embedded Tutorial Helper and the Market Briefing Assistant both
   explain how to copy the name from **Connect personal news in Command Center** and use
   **Command Center → Main Sequence Foundry → Secrets** in the matching Environment.
   Ask each Agent, “What should I do if access is denied, the name is missing, or Finnhub
   rejects my key? Explain only; don't check my account.” Require three distinct answers:
   check permissions, create only a confirmed missing Secret, or update the existing value.
   Neither chat may ask for the key. Each tester saves their own valid Finnhub key there.
   Record only status/identities; never retain values or credential-bearing network captures.
5. Ask for a briefing. Require semantic native-news and application-MCP calls and a direct
   non-empty A2A answer with observations, timestamp, source attribution and no fabricated
   ETF/news causality. Inspect sanitized results/history for values. A metadata-only “connected”
   result is not provider success. Verify that one person's conversation/state cannot select the
   other's Secret and that another branch cannot reach this Environment's connection.
6. With explicit authority over designated test Secrets, rotate the value under the same name in
   Command Center Secrets. Test deletion, invalid provider keys and revoked access separately.
   Require access failures to stop without recommending replacement. To test read denial,
   the test Secret's owner revokes the
   `value_reader` binding they gave another test user (`mainsequence secrets access list
   <SECRET_UID>`, then `mainsequence secrets access revoke <SECRET_UID> <BINDING_UID>`), and that
   user's next read must be refused. The owner keeps access. Test an ended delegation and ensure
   there is no workload retry. Never mutate an unrelated user's Secret. Record absence of a
   suitable test principal/object as a blocked check, not a pass. The teardown runner does not own
   personal news Secrets and must not delete them with tutorial workloads.

Record each result with branch, commit, versions, exact public target IDs, timestamp and sanitized
evidence. Both branches now pin compatible Tau releases with per-Agent resource selection;
main retains stable-only dependency resolution. Do not claim two-branch completion from a
development result. A local TAU refusal proves only the no-requester guard, not hosted delegation.

## CI policy

Ordinary pull-request and push CI must never present itself as tutorial evaluation. It does not
receive live platform credentials and cannot satisfy any live checkpoint. A hosted evaluation
workflow must use an isolated, explicitly authorized backend, require manual dispatch, retain its
evidence artifact, and enforce the same three confirmations. Do not schedule destructive tests
against a shared environment.

## Multiple-Agent inventory and role-only cleanup

Schema 7 inventories durable Agents as well as releases. Agents share api/tau/main.py, so the
adapter reads the branch's public workflow_runs and follows exact deployment targets to prove
resource-key bindings. It refuses missing or ambiguous evidence; it never chooses a display name
or treats a shared source path as identity. Backend history is bounded: if the necessary binding
is not exposed, stop and obtain current authoritative evidence, not a guessed deletion target.

Use helper or briefing for role-only plans, agent for both, or deployments/full for the broader
existing scopes. Role-only plans retain the other Agent and shared images. All plans retain the
same exact-UID, branch, clean-worktree, active-run and hash confirmation gates. An Agent's release
must disappear before deleting a remaining durable identity; a changed binding stops deletion.
Re-inventory before claiming cleanup. Old schema plans cannot be replayed.

Inventory of an already-unbound Agent with no public branch attribution cannot prove its owner;
never guess from its name. Such an orphan needs authoritative ownership evidence and is not an
automatic cleanup target.

After deployment, verify both keys on each branch: selected prompt/skills/extensions, catalogues
and direct A2A answers with GPT 5.6 Luna. Local Tau loads the whole workspace and cannot prove
hosted selection. The Helper must lack the news pair; only the briefing Agent receives it.
