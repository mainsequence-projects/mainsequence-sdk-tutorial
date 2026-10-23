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
  re-created the API release with a new UID, URL and workload User. Assign that API User its
  namespace `data_writer` role with the helper below, and let consumers name the API by repository and key,
  never by UID. Keep `tutorial_api` stable. The development frontend names this branch's release,
  never main's.
- Publish with a plain `git push`; the workflow files decide what deploys. Since SDK 9.0.5,
  `mainsequence code-repository sync` only refreshes `uv.lock`, the environment, and
  `requirements.txt` after a dependency change. Raise the version in `pyproject.toml` yourself.
- Keep FastAPI entrypoints under `api/**/main.py` so platform discovery can find them.

## MetaTables access

- The locked MetaTables 0.1.52 client needs a compatible, initialized hosted API. Before a push,
  verify that runtime. For existing tutorial storage, verify its namespace owner, Job editor Team and API
  data_writer role. The pipeline Job operates updaters and therefore needs editor too.
- Run `scripts/prepare_metatables_access.py` to preview the operator setup, and `--apply` only
  when authorized. It uses Namespace.grant_role and Team.add_member; it never creates namespaces
  or migrates hosted storage. A person managing the namespace's creating Job can bootstrap access;
  no ordinary admin-only gate applies. The first migration creates the namespace when needed.
- Re-created Job Users need editor Team membership; a re-created API needs its own data_writer
  role. Use --separate-api-access only after reviewing a preview that shows the API's old editor
  membership or binding. The helper removes only that API membership/binding, preserves other
  members and unrelated grants, and verifies effective roles. An unexpected stronger role stops it.
  The human namespace owner, Team and namespace are durable foundations, not teardown targets.
- Both branch workflows use API 3.0.0: branch reader, cross-repository policy reader, runner on
  the named market Job, and user on the API called by the Helper. Preserve all resource keys,
  the single workflow file and its migration-first execution graph. Live backend validation is
  still required; source checks alone do not prove a workflow can deploy.
- The Helper consumes the API and has no direct table grant.
- A successful setup is not a successful migration: verify the hosted JobRun. See the
  [learner setup](index.md#give-the-tutorial-tables-clear-roles) for the Team layout.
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
