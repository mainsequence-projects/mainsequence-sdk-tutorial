# Maintainer guide

This page holds the working rules for people and coding agents who change this CodeRepository. It
is not part of the beginner's path. `AGENTS.md` keeps only a short summary, because Tau loads that
file into the Tutorial Helper's context; the Helper's own runtime instructions are
`.tau/SYSTEM.md`.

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
- Do not add credentials, `.env` contents, backend-private payloads, Organization Environment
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
  re-created the API release with a new UID, URL and workload User. Grant a re-created workload
  User its MetaTables roles again (below), and let consumers name the API by repository and key,
  never by UID. Keep `tutorial_api` stable.
- The workflow uses API `3.0.0`, and each `access` entry declares the smallest policy the code
  needs: every workload holds `reader` on its own branch and on `MetaTables`, the API `runner` on
  the market Job (it lists the Job and its runs and starts a run), and the Helper `user` on the
  API. `tests/test_code_repository_workflow.py` pins them. Never declare access the code does not
  use, and never grant one workload access to another from code: the platform refuses it.
- Publish with a plain `git push`; the workflow files decide what deploys. Since SDK 9.0.5,
  `mainsequence code-repository sync` only refreshes `uv.lock`, the environment, and
  `requirements.txt` after a dependency change. Raise the version in `pyproject.toml` yourself.
- Keep FastAPI entrypoints under `api/**/main.py` so platform discovery can find them.

## MetaTables access

- The locked MetaTables 0.1.51 client needs a compatible, initialized hosted API at that release
  or later. Check its runtime before a push.
- Nobody creates the namespace by hand or before a push. In a new Environment the first migration
  creates `mainsequence-sdk-tutorial` and gives the migration Job `editor`; the people who manage
  that Job then grant an owner (a person or a Team of people) and the other workloads' roles. That
  first push stops at `populate_market` until the market Job has its roles; the next push
  completes the sequence. See the [learner setup](index.md#give-each-workload-its-table-roles).
- Each workload's roles, in every Environment:

  | Workload | Roles |
  |---|---|
  | `tutorial-migration-job` | `editor` on the namespace |
  | `tutorial-market-pipeline-job` | `editor` on `…__daily_market_bar` and `…__daily_market_metric`, `data_writer` on `…__asset`; or `editor` on the namespace |
  | `tutorial_api` | `data_viewer` on the namespace, `data_writer` on `…__user_profile` |
  | `tutorial-harness-agent` | none: it works through the API's MCP tools |

  Each `…` stands for `mainsequence_sdk_tutorial`. Grant with the namespace's or table's Access
  panel in that Environment's MetaTables Admin, or with `grant_role`.
- Workloads never grant roles and are never `owner`: a namespace owner or a person who manages the
  workload grants it, and Organization admins hold every action. Keep the API out of any Team that
  holds `editor`, because a Team's role applies to every member.
- The canonical tutorial's two namespaces predate roles. An Organization admin granted each its
  first owner once. Their former owning Team (`mainsequence-sdk-tutorial-<Environment>`) still
  holds `editor` from the old Writer grant, which gives every member workload, the API included,
  more than it needs: the owner grants the roles above directly, then lowers or removes that Team
  binding.
- A re-created workload User has no roles until they are granted again. A re-created migration
  Job fails with `namespace_access_required` until an owner grants it `editor`. Teardown keeps
  the namespace and its owners; the rebuilt workloads need their roles again.
- A successful grant is not a successful migration: verify the hosted migration JobRun's log.
- Platform branch identity does not select a MetaTables DataSource; verify each consumer's and
  producer's connection before claiming data isolation.

## API request identity

- The tutorial API installs request identity itself: `api/tutorial_api/main.py` calls
  `mainsequence.server.fastapi.install_request_identity(app)` exactly once, where it creates the
  app, and routes read the caller with `User.get_logged_user()`. The Pod Deployment Orchestrator
  refuses to serve a FastAPI app without that declaration.
- Route code never reads identity headers or `request.state` identity, and never uses the
  process's own SDK session as the caller.
- Public routes exist only through the workflow's `public_ingress`, which the tutorial leaves
  empty, so every route needs a caller, locally too: a Bearer token from `mainsequence auth token`.
- `tests/test_request_identity.py` builds the app in local and simulated released modes. The
  copied SDK `api_surfaces` skill documents this installation, requester-bound calls, and
  `install_mcp`; `request.state` identity is only its projection, never a separate resolver.

## The Tutorial Helper's tools

- The Helper's tools are the tutorial API's read-only MCP catalogue
  (`src/mainsequence_sdk_tutorial/tutorial_mcp.py`), which it discovers with
  `tutorial_api__list_tools` and runs with `tutorial_api__call_tool`. In a shell or manual
  workflow, the installed `mainsequence-tutorial-helper` CLI reads the same lookup service. Do not
  call both for one answer unless the task explicitly requires cross-verification.
- The deployed Helper has no tools of its own. Keep `TAU_EXCLUDE_BASE_TOOLS` and
  `TAU_EXCLUDE_MAINSEQUENCE_MCP` set to `true` in its workflow `env_vars`, and add any new Helper
  operation to the API's MCP catalogue, over the same services as the HTTP routes.
- MCP tools never accept an identity, UID, token or Environment argument, and their errors never
  quote submitted values.
- `.tau/extensions/tutorial_tools/extension.py` registers the three documentation tools only when
  Tau runs locally, where application MCP is unavailable; it registers nothing hosted.
- Runtime behavior belongs in `.tau/SYSTEM.md` and the `tutorial-guidance` skill, never in
  `AGENTS.md`.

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
- CodeRepository architecture and Command Center guidance are platform-owned skills that the
  authenticated platform refresh installs under `.agents/skills/mainsequence_platform/`; select
  them from the installed platform catalog rather than a hardcoded path.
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
