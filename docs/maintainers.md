# Maintainer guide

This page holds the working rules for people and coding agents who change this CodeRepository. It
is not part of the beginner's path. `AGENTS.md` is the development summary. Both deployed roles
share `.tau/AGENTS.md` and select their own prompts under `.tau/system_prompts/`.

## Scope of the CodeRepository

- This is the canonical, self-contained `mainsequence-sdk-tutorial` CodeRepository. Maintain one
  continuous beginner learning path, not a collection of tutorials.
- Keep all learner documentation, source, recorded fixtures, release entrypoints, and tests here.
- The taught product is one connected market-data flow: real public ETF bars → measured returns
  and volatility → a contract-bearing FastAPI API → Command Center and other authorized API
  clients.
- Write for a learner who understands neither Python nor financial engineering: introduce each
  concept before its command, explain the result in plain language, and connect every checkpoint
  to the next one.
- Never replace the recorded market fixture with invented or random observations. Live producer
  runs may call the documented no-key Yahoo Finance source; ordinary code tests use the recorded
  fixture and are never accepted as evidence that the live tutorial works.
- Declare durable CodeRepository, table, Job, API, and Command Center contract identities once in
  `src/mainsequence_sdk_tutorial/contracts.py`.
- Pin external Command Center wire contracts under `contracts/command-center-sdk/` and validate API
  discovery and responses against the pinned schemas. Do not recreate those schemas in Python.
- Do not add credentials, `.env` contents, internal payloads, Organization Environment
  selectors, or workstation-specific paths to source or documentation. A CodeRepositoryBranch
  implies its backend-assigned Environment.

## Migrations

- Treat `0001_initial_tutorial_product.py` as immutable migration history. Evolve the schema with a
  new revision.
- Hosted MetaTables runtimes are migrated only by the deployment workflow's migration Job
  (`tutorial-migration-job`, `scripts/migrate_tutorial.py`), which runs before the FastAPI release
  and the Tutorial Helper deploy. Never run `metatables migrations upgrade` or `downgrade` without
  `--local`, and never migrate at application startup. Local development runs
  `metatables --local migrations upgrade --provider mainsequence_sdk_tutorial.migrations:migration`.
- Keep every revision usable by the release that is still deployed: add first, then drop or rename
  in a later release.

## Workflow and publishing

- Never rename a workflow resource key or move it to another workflow file. The backend binds Jobs
  and releases by file path plus key, and a push that renames or moves one deletes the old target
  and creates a new one. Only the Tutorial Helper's Agent and release follow a moved declaration.
- The one approved exception renamed the API key from `tutorial-fastapi-release` to
  `tutorial_api`, the Helper's MCP tool prefix, which must match `^[a-z][a-z0-9_]{0,39}$`. That push
  re-created the API release with a new UID, URL and workload User. It keeps its MetaTables role
  through the branch (below); let consumers name the API by repository and key,
  never by UID. Keep `tutorial_api` stable.
- The workflow uses API `3.0.0`, and each `access` entry declares the smallest policy the code
  needs: the API and the two deployment Jobs hold `reader` on their own branch and on
  `MetaTables`, both Agents `reader` on their own branch, the API `runner` on
  the market Job (it lists the Job and its runs and starts a run), and the Helper `user` on the
  API. `tests/test_code_repository_workflow.py` pins them. Never declare access the code does not
  use, and never grant one workload access to another from code: the platform refuses it.
- `tutorial-artifact-check-job` (`scripts/artifact_check.py`) is not part of the learner's path
  and is in no execution step: a push creates it and prepares its image, and nothing runs it. A
  run stores a file as an Artifact, reads it back from storage at its signed address and fails
  when the two differ, so a run that succeeds shows that a workload reaches the storage of the
  Organization's cloud in both directions. The platform's own tests of a cloud run it; run it
  by hand to check an Environment. It declares no access: its upload creates the Bucket
  `<repository-slug>-artifact-check`, its own identity owns what it creates, and it deletes the Bucket
  before the run ends. A failed run is evidence about the platform, not a reason to change the
  Job.
- Publish with a plain `git push`; the workflow files decide what deploys. Since SDK 9.0.5,
  `mainsequence code-repository sync` only refreshes `uv.lock`, the environment, and
  `requirements.txt` after a dependency change. Raise the version in `pyproject.toml` yourself.
- Keep FastAPI entrypoints under `api/**/main.py` so platform discovery can find them.

## MetaTables access

- The locked MetaTables 0.1.103 client needs a compatible, initialized hosted API at that release
  or later. Check its runtime before a push. System revision `0024_namespace_schemas`
  does not relocate existing hosted rows. If old prefixed tables remain in `public`,
  stop before publication and coordinate a separate migration with the owner. Verify
  the ledger, data, grants, foreign keys and dependent SQL before resuming.
- Keep the hyphenated migration provider key and workflow slug separate from the
  normalized SQL schema. Keep legacy catalog identifiers for external consumers.
  Resolve tables by namespace and short name, scoped to the intended DataSource.
  Model metadata, including concepts, is synchronized at migration finalization;
  it does not require an empty Alembic revision.
- New copies set `CODE_REPOSITORY_NAME` once before the first migration and run
  `uv run python -m mainsequence_sdk_tutorial.repository_setup --write` on each branch.
  Keep the original revision directory and maintenance allowlist. Check the setup command
  without `--write` before publishing. The registered name determines both table and Job names.
- Nobody creates the namespace by hand or before a push, and nobody grants the tutorial's
  workloads a role on it. The first migration creates the repository's namespace
  (`mainsequence_sdk_tutorial` for the reference copy), and this repository branch owns it. See the
  [learner setup](index.md#how-each-workload-gets-its-table-roles).
- Every workload of the branch (`tutorial-migration-job`, `tutorial-market-pipeline-job`,
  `tutorial_api`, `tutorial-harness-agent`) holds `editor` on the namespace through the branch,
  also after it is renamed or recreated. The migration provider declares the same role with
  `branch_access` (`src/mainsequence_sdk_tutorial/migrations/__init__.py`); keep it at most
  `editor` and never `owner`.
- Never add a workload User to a Team to give it a role, and never grant one workload User a role
  directly: a recreated workload gets a new User, while its branch stays the same.
- Workloads never grant roles. People get roles on the namespace themselves or through a Team;
  another repository's workloads get one when an owner grants their branch.
- A migration refused with `namespace_access_required` means this branch does not own the
  namespace: with `owning_branch_uid` another application owns the name; without it the namespace
  is older than branch ownership. Read the error before changing anything.
- A successful migration is checked in the hosted migration JobRun's log, not in a role listing.
- Platform branch identity does not select a MetaTables DataSource; verify each consumer's and
  producer's connection before claiming data isolation.

## API request identity

- The tutorial API installs request identity itself: `api/tutorial_api/main.py` calls
  `mainsequence.server.fastapi.install_request_identity(app)` exactly once, where it creates the
  app, and routes read the caller with `User.get_logged_user()`. The platform launcher
  refuses to serve a FastAPI app without that declaration.
- Route code never reads identity headers or `request.state` identity, and never uses the
  process's own SDK session as the caller.
- Public routes exist only through the workflow's `public_ingress`, which the tutorial leaves
  empty, so every route needs a caller, locally too: a Bearer token from `mainsequence auth token`.
- `tests/test_request_identity.py` builds the app in local and simulated released modes. The
  copied SDK `api_surfaces` skill documents this installation, requester-bound calls, and
  `install_mcp`; `request.state` identity is only its projection, never a separate resolver.

## The two tutorial Agents

Preserve tutorial-harness-agent as the Helper and tutorial-market-briefing-agent as the briefing
role. Both use api/tau/main.py, but identity is branch plus workflow key, never source path or
display name. Only the Helper uses .agents/agent_card.json; the briefing card is in spec.agent_card.

Runtime skills live under .tau/skills and selected prompts under .tau/system_prompts.
Shared .tau/AGENTS.md rules apply to both. Root AGENTS.md and .agents skills are for developers.

Both exclude base coding tools and central platform MCP. Both register the approved tutorial API
catalogue; that registration does not filter individual methods or grant permissions.
The Helper selects tutorial_tools (local-only documentation registration), with no delegation.
Only the briefing role selects personal_briefing and acts_for_requester. Keep delegation required,
no personal Secret grant on either workload, and no key in chat, arguments, results or logs.
The companion site displays the Secret name from the authenticated viewer. The person manages
the value in Command Center → Main Sequence Foundry → Secrets in the matching Environment.
The site never handles the key. Only the trusted news tool reads and uses it in the same turn.

The single execution graph deploys each role after the API, migration and data prerequisites.
Verify each role independently with GPT 5.6 Luna. Local Tau loads every .tau resource, so hosted
selection and requester-bound access require real platform evidence.

## Live maintenance

- For live maintenance, read the [integration-testing procedure](integration-testing.md) and route
  tutorial-owned partial or full branch teardown through `mainsequence-tutorial-test`.
- Never reconstruct the deletion order in an external task, or hand-delete around its
  exact-identity, clean-worktree, active-run, dry-run, and confirmation gates.
- A suspected SDK or platform defect is evidence for the maintenance issue-candidate workflow; do
  not teach a private workaround as supported behavior.

## Skills and SDK guidance

- Main Sequence SDK guidance is the SDK-owned tree under `.agents/skills/mainsequence/`.
  SDK 9.0.24 ships it only in the skills; no command edits `AGENTS.md`.
- CodeRepository workflow, release and Command Center guidance are platform-owned skills that the
  authenticated platform refresh installs under `.agents/skills/mainsequence_platform/`; select
  them from the installed platform catalog rather than a hardcoded path.
- Keep generated instructions and connection metadata local. Publish only the three package
  pins, never the platform manifest. Check staged changes after any skill refresh.
- Copied skill sentinels (`PINNED_FROM.txt`) record package-relative `skills_path` values; replace
  an absolute workstation path a refresh writes before committing.
- Tau runtime implementation lives under the separately versioned `.agents/skills/ms_tau_sdk/`
  tree.
- Table models, migrations, SQL operations, and time-index updates use the independent
  `mainsequence-metatable` package and its copied `.agents/skills/metatables/` procedures.

## Before handing off a change

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```
