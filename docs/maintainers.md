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
  re-created the API release with a new UID, URL and workload User. Grant a re-created workload
  User its table roles again (see below), and let consumers name the API by repository and key,
  never by UID. Keep `tutorial_api` stable. The development frontend names this branch's release,
  never main's.
- Workflow files use API `3.0.0`, the only version the platform accepts: each `access` entry names
  a `policy`. Declare the smallest policy the code needs and cite that code in the file. The API
  holds `runner` on the market Job because it only lists the Job and its runs and starts a run
  (`SDKMarketRefreshGateway` in `market_refresh.py`); the Helper holds `user` on the API because it
  only calls it. Never declare an object the Environment does not have.
- Publish with a plain `git push`; the workflow files decide what deploys. Since SDK 9.0.5,
  `mainsequence code-repository sync` only refreshes `uv.lock`, the environment, and
  `requirements.txt` after a dependency change. Raise the version in `pyproject.toml` yourself.
- Keep FastAPI entrypoints under `api/**/main.py` so platform discovery can find them.

## MetaTables access

- The locked MetaTables 0.1.51 client needs the Environment's hosted MetaTables API at 0.1.51 or
  newer, initialized with no pending system migrations. Verify its runtime before a push.
- Table access is MetaTables roles (ADR 0024). The namespace `mainsequence-sdk-tutorial`'s owner
  grants each workload the smallest role it needs, per Environment:
  - migration Job: `editor` on the namespace;
  - market Job: `editor` on `mainsequence_sdk_tutorial__daily_market_bar` and
    `mainsequence_sdk_tutorial__daily_market_metric`, whose updaters it runs, and `data_writer`
    on `mainsequence_sdk_tutorial__asset`, which it upserts;
  - API: `data_viewer` on the namespace and `data_writer` on
    `mainsequence_sdk_tutorial__user_profile`;
  - the Helper consumes the API and holds no table role.
- No script, Job or API prepares the namespace or grants roles: workloads are refused, and the old
  `scripts/prepare_metatables_access.py` (Team Writer through removed routes) was deleted. In a new
  Environment the first migration creates the namespace and gives the migration Job `editor`; a
  person who manages that Job grants `owner` to themselves or to a people-only Team, then grants
  the roles above. Both tutorial namespaces predate roles: an Organization admin granted their first
  owner, and the converted Team `editor` binding is replaced by the per-workload roles (grant first,
  then revoke the Team binding). Re-grant after a workload is re-created. Namespaces are durable
  foundations, not teardown targets.
- A successful grant is not a successful migration: verify the hosted JobRun. See the
  [learner setup](index.md#give-each-workload-the-table-roles-it-needs) for the roles and how to
  grant them.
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

## The Tutorial Helper's tools

- The Helper's tools are the tutorial API's read-only MCP catalogue
  (`src/mainsequence_sdk_tutorial/tutorial_mcp.py`), which it discovers with
  `tutorial_api__list_tools` and runs with `tutorial_api__call_tool`. In a shell or manual
  workflow, the installed `mainsequence-tutorial-helper` CLI reads the same lookup service. Do not
  call both for one answer unless the task explicitly requires cross-verification.
- Apart from the personal-news pair below, the deployed Helper has no tools of its own. Keep
  `TAU_EXCLUDE_BASE_TOOLS` and `TAU_EXCLUDE_MAINSEQUENCE_MCP` set to `true` in its workflow
  `env_vars`, and add any new Helper operation to the API's MCP catalogue, over the same services
  as the HTTP routes.
- MCP tools never accept an identity, UID, token or Environment argument, and their errors never
  quote submitted values.
- `.tau/extensions/tutorial_tools/extension.py` registers the three documentation tools only when
  Tau runs locally, where application MCP is unavailable; it registers nothing hosted.
- The separate `.tau/extensions/personal_briefing/extension.py` registers the Helper's only native
  tools, `tutorial_news_connection` and `tutorial_personal_news`, which check and use a requesting
  person's Finnhub connection (checkpoint 11). It stays in Tau because only the Agent's turn holds
  the person's delegation: the API receives the requester's identity but cannot use it to read
  that person's Secret. Follow the version-matched Tau security skill. Never accept Secret values,
  Secret names, user UIDs, or arbitrary URLs as tool arguments. Use required delegation, return
  only whitelisted business fields, and keep secrets out of results, logs, and shared state.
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
- CodeRepository workflow, release and Command Center guidance are platform-owned skills that the
  authenticated platform refresh installs under `.agents/skills/mainsequence_platform/`; select
  them from the installed platform catalog rather than a hardcoded path.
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
