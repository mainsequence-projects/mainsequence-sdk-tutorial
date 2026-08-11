# Build one real market-data product with MainSequence

This is one tutorial with one outcome. You will publish real daily market bars for three familiar
exchange-traded funds, measure their returns and volatility, expose the published data through a
FastAPI contract understood by Command Center, and view the same API in Streamlit.

You do not need to be a software developer or a finance specialist. Every checkpoint explains the
idea before the command and tells you what the result means.

## Before you begin

You need the supported `mainsequence` CLI, `uv`, access to the non-production tutorial Project,
and permission to create its data and runtime resources. Run every command from the Project root.

The live source is Yahoo Finance through `yfinance`. It requires no API key and is appropriate for
this educational exercise, but it is not a promised production feed. Provider availability and
data usage remain subject to Yahoo's terms. Offline tests use the recorded fixture in
`tests/fixtures/` and never call the network.

Never display, paste, or commit `.env`. The file binds this checkout to its Project and may contain
authentication material.

## Checkpoint 0 — understand the Project and its skills

A Main Sequence **Project** is more than a Python folder. It connects one source repository to a
ProjectBranch, its backend-assigned Organization Environment, governed data, executable images,
Jobs, and released applications.

The local checkout is also enriched for coding agents:

- `AGENTS.md` holds this Project's permanent working rules plus a managed Main Sequence section.
- `.agents/skills/mainsequence/` contains version-matched procedures from two authorities:
  SDK-owned execution skills and platform-owned concept/lifecycle skills.
- `.agents/skills/mainsequence/PINNED_FROM.txt` records the installed SDK version and hashes of the
  platform resources that were retrieved.

This matters because a general coding agent should not guess how a DataNode is registered, where a
FastAPI release is discovered, which identity belongs to a ProjectBranch, or what Command Center
expects on the wire. The Project-local skills route the agent to the current supported contract
before it changes code or platform state. In this Project, for example:

- `data_publishing/data_nodes` governs the producer and transformation;
- `data_publishing/meta_tables` and `meta_table_migrations` govern the table contracts;
- `application_surfaces/api_surfaces` governs FastAPI discovery and release;
- `command_center/` explains the platform connection lifecycle;
- `platform/project_design` keeps the whole product architecture coherent.

The skills do not turn business logic into magic and do not contain credentials. Project-specific
facts still live in this repository. The skills explain how to implement those facts safely.

Inspect the current pin:

```bash
mainsequence --version
sed -n '1,80p' .agents/skills/mainsequence/PINNED_FROM.txt
```

For a newly set-up Project with no sentinel, or after intentionally updating the SDK, the supported
enrichment sequence is:

```bash
mainsequence project update-sdk --path .
mainsequence project update_agent_skills --path .
mainsequence project update AGENTS.md --path .
```

Do not refresh the managed tree on every run when its `sdk_version` already matches. The generated
managed block may be refreshed; the tutorial-specific section at the top of `AGENTS.md` must remain.

Checkpoint proof: you can explain that Project skills give an agent current implementation and
platform guidance, while this repository owns the actual market product and its tutorial.

## Checkpoint 1 — confirm the canonical Project

Confirm the authenticated user and the Project detected from this checkout:

```bash
mainsequence user
mainsequence project current --debug
git status --short --branch
git remote get-url origin
```

The durable identity is:

```text
Project name: mainsequence-sdk-tutorial
Project UID: 6ef49578-7630-45a9-b968-5f00fb8f1ff9
Repository: mainsequence-projects/mainsequence-sdk-tutorial
Branch: main
```

The branch implies its backend-assigned Organization Environment. Application code must not ask a
learner to provide an `organization_project_environment_uid`.

If authentication has expired, use the supported login flow and then refresh this checkout's
token without printing it:

```bash
mainsequence project refresh_token --path .
```

Checkpoint proof: the CLI reports the expected Project and branch, and you know whether the Git
working tree already contains changes that belong to someone else.

## Checkpoint 2 — inspect one connected product

Install the declared dependencies and run the offline gates:

```bash
uv sync
uv run pytest
uv run ruff check .
```

The flow is deliberately connected:

```text
Yahoo Finance
    │ real completed OHLCV bars for SPY, QQQ, IWM
    ▼
DailyMarketBar DataNode ──writes──> daily_market_bar TimeIndexMetaTable
    │ explicit dependency
    ▼
DailyMarketMetric DataNode ──writes──> daily_market_metric TimeIndexMetaTable
    │ governed reads through stable table identifiers
    ▼
FastAPI ──same tabular contract──> Command Center and Streamlit
```

The important files are:

| File | Beginner meaning |
|---|---|
| `src/mainsequence_sdk_tutorial/contracts.py` | One source for Project, table, Job, release, and Command Center identities |
| `src/mainsequence_sdk_tutorial/models.py` | The governed instrument, market-bar, and measurement table contracts |
| `src/mainsequence_sdk_tutorial/migrations/` | The ordered database changes; applied history is never rewritten |
| `src/mainsequence_sdk_tutorial/market_data.py` | The source DataNode and the small Yahoo provider boundary |
| `src/mainsequence_sdk_tutorial/market_metrics.py` | The transformation DataNode and understandable measurements |
| `src/mainsequence_sdk_tutorial/command_center_api.py` | Exact Command Center discovery and tabular response construction |
| `contracts/command-center-sdk/` | Wire schemas pinned to one Command Center SDK Git commit |
| `api/tutorial_api/main.py` | Thin HTTP routes over the published data |
| `dashboards/tutorial_price_dashboard/app.py` | A consumer of those HTTP routes, not another database reader |
| `tests/fixtures/` | Recorded real observations that keep tests offline and reproducible |

The three instruments are SPY, QQQ, and IWM. They track different parts of the US equity market,
so their prices and measurements have a real interpretation. Nothing in the pipeline generates a
random price.

Checkpoint proof: all offline gates pass, and you can point from the external source through both
DataNodes to the two API consumers.

## Checkpoint 3 — migrate and seed the data contracts

A Python model describes a table; a migration creates the physical structure and coordinates its
governed MetaTable registration.

Revision `0001` is retained as immutable history. Revision `0002` adds the real market-bar and
derived-metric tables. Apply the current head:

```bash
uv run --env-file .env mainsequence migrations current \
  --provider mainsequence_sdk_tutorial.migrations:migration

uv run --env-file .env mainsequence migrations upgrade \
  --provider mainsequence_sdk_tutorial.migrations:migration \
  head

uv run --env-file .env mainsequence migrations current \
  --provider mainsequence_sdk_tutorial.migrations:migration
```

Seed the instrument master twice:

```bash
uv run --env-file .env python scripts/seed_instruments.py
uv run --env-file .env python scripts/seed_instruments.py
```

The operation inserts SPY, QQQ, and IWM or refreshes their names. The second call proves that the
natural symbol identity prevents duplicates.

Confirm the three current table identities:

```bash
uv run --env-file .env mainsequence meta-table list \
  --filter identifier=mainsequence_sdk_tutorial__asset

uv run --env-file .env mainsequence meta-table list \
  --filter identifier=mainsequence_sdk_tutorial__daily_market_bar

uv run --env-file .env mainsequence meta-table list \
  --filter identifier=mainsequence_sdk_tutorial__daily_market_metric
```

The old `mainsequence_sdk_tutorial__daily_price` table may still be visible because revision `0001`
created it. It is migration history, not the current product, and no current producer writes to it.

Checkpoint proof: the migration reports revision `0002`, each current identifier resolves to one
active MetaTable, and repeated seeding returns the same three symbols.

## Checkpoint 4 — run the source and transformation together

Run the root of the dependency tree:

```bash
uv run --env-file .env python scripts/market_pipeline_launcher.py
```

This one command performs two ordered updates:

1. `DailyMarketBar` downloads completed daily observations from Yahoo and publishes open, high,
   low, close, adjusted close, and volume.
2. `DailyMarketMetric` reads that published dependency and calculates three measurements.

The measurements are intentionally simple and real:

- **daily return** answers, “By what fraction did adjusted close change since the previous trading
  session?” It is `today / previous - 1`.
- **20-session return** compares today's adjusted close with the close 20 trading sessions earlier.
- **20-session realized volatility** measures how much the latest 20 daily returns varied, then
  scales that daily variation by `sqrt(252)` to a conventional annualized value.

The first 20 observations are the warm-up needed for a 20-session measurement, so the measurement
table begins later than the bar table. That is expected, not missing data.

Run the same command again:

```bash
uv run --env-file .env python scripts/market_pipeline_launcher.py
```

On the same day it may report no new rows. The source requests only days after its recorded
progress, and the transformation emits only measurements after its own progress. A weekend or
market holiday can also produce no new completed session. Empty incremental output is safe; a
duplicate `(time_index, asset_identifier)` is not.

Checkpoint proof: both current table identifiers resolve, measurements exist after their warm-up,
and a second run does not duplicate the row grain.

## Checkpoint 5 — inspect and share the published product

Read both datasets through their logical identifiers:

```bash
uv run --env-file .env python scripts/inspect_market_data.py
```

This script is a consumer. It uses `APIDataNode.build_from_identifier(...)`; it does not know a
physical database name and does not import the producer's calculation.

For the permission exercise, select one authorized non-production test user. Grant view access to
the **derived metric MetaTable**, verify it, and remove only the grant you added:

```bash
uv run --env-file .env mainsequence meta-table can_view \
  <DAILY_MARKET_METRIC_META_TABLE_UID>

uv run --env-file .env mainsequence meta-table add_to_view \
  <DAILY_MARKET_METRIC_META_TABLE_UID> <TEST_USER_UID>

uv run --env-file .env mainsequence meta-table remove_from_view \
  <DAILY_MARKET_METRIC_META_TABLE_UID> <TEST_USER_UID>
```

Sharing applies to the published table, not to the Python class that produced it. Never guess a
user UID and never remove a grant you did not create.

Checkpoint proof: the inspection script shows real OHLCV rows plus derived measurements, and the
temporary access grant is visible before it is removed.

## Checkpoint 6 — expose the product for Command Center

The API is not an arbitrary JSON example. It implements two exact wire contracts vendored from
Command Center SDK commit `14bddb3ed97bebecb4d25a832fa705f2b8e610ec`:

- `command-center.adapter_from_api.discovery@v1` describes the provider and its operations;
- `core.tabular_frame@v1` defines every query response body.

This is where the Project skills matter in practice. The FastAPI skill routes an agent to the
platform's `api/**/main.py` discovery convention. The Command Center skills and pinned SDK contract
tell it to expose a well-known discovery document and exact row-oriented tabular bodies. Without
that context, an API can be perfectly valid FastAPI and still be unusable by Command Center.

Start the API:

```bash
uv run --env-file .env uvicorn api.tutorial_api.main:app \
  --host 127.0.0.1 \
  --port 8001
```

In another terminal, inspect the API boundaries:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/deployment-context
curl http://127.0.0.1:8001/.well-known/command-center/connection-contract
curl 'http://127.0.0.1:8001/market/bars?symbol=SPY&max_rows=5'
curl 'http://127.0.0.1:8001/market/metrics?symbol=SPY&max_rows=5'
curl 'http://127.0.0.1:8001/market/latest?symbol=SPY'
```

`/health` proves only that the API process can answer; its text says so. The three `/market/...`
routes prove that the process can read published platform data. Their bodies already contain
`status`, `columns`, `rows`, `fields`, and metadata in the canonical contract. Command Center does
not extract or repair arbitrary JSON.

`/deployment-context` is different: it is a read-only teaching diagnostic. Locally it says
`local-unassigned`. In a released runtime the backend injects a complete ProjectBranch context, so
the route can display `main` as `PRODUCTION` or `development` as `DEVELOPMENT PREVIEW`. The route
accepts no input, returns no Organization Environment UID, and does not select an environment.

The local browser-facing contract declares no secret fields. The API process uses the Project SDK
session from `.env`; those credentials are never sent to the browser.

Checkpoint proof: discovery lists `listMarketBars`, `listMarketMetrics`, and
`latestMarketSnapshot`, every declared query returns `core.tabular_frame@v1`, and the local
deployment diagnostic makes no false claim about a deployed environment.

## Checkpoint 7 — use the API in Command Center

Keep FastAPI running. In a local Command Center development instance, create one connection of type
`command_center.adapter_from_api` and select **Debug Direct** transport.

Use:

```text
Debug API base URL: http://127.0.0.1:8001
Secrets: none
```

Choose **Discover contract**. The browser loads the well-known route, so it can render the three
query operations without provider-specific frontend code. Execute `latestMarketSnapshot`, then
`listMarketBars` and `listMarketMetrics` for SPY.

Debug Direct is deliberately browser-to-local-API and uses `credentials: omit`. The tutorial API
allows the local Command Center development origins on port 5173. It does not add a token field or
teach browser authentication.

After the API is released at a backend-reachable HTTPS URL, the same connection type can use
**Backend Proxy** transport. The connection identity and operation payloads stay the same; the
Command Center backend then owns discovery, policy, execution, and any future secret injection.

Checkpoint proof: Command Center discovers the contract and displays the same SPY values returned
by the direct curl requests.

## Checkpoint 8 — view the same API in Streamlit

With FastAPI still running, start the dashboard:

```bash
uv run --env-file .env streamlit run \
  dashboards/tutorial_price_dashboard/app.py
```

Select SPY, QQQ, and IWM. The dashboard requests `/market/latest`, `/market/bars`, and
`/market/metrics`. It does not read a MetaTable directly. That makes the Command Center exercise
and the dashboard an honest comparison of two consumers of one API contract.

The dashboard also reads `/deployment-context`. Local FastAPI shows `LOCAL DEVELOPMENT`; later,
entering the released main or development API URL gives an obvious production or preview banner.
That banner is presentation, not authorization. Data access remains bound to the API runtime's
backend-derived ProjectBranch.

For a non-local API, enter its root in the sidebar or set the project-owned
`TUTORIAL_API_BASE_URL` configuration value through the supported release environment workflow.
Do not hard-code a workstation URL into source.

Checkpoint proof: the displayed snapshot, price history, and measurements agree with FastAPI and
Command Center for the selected symbol.

## Checkpoint 9 — version, schedule, and release one revision

An image freezes one pushed Project revision. A Job points to an entrypoint in that image. A
JobRun is one observable execution attempt. A ResourceRelease deploys a discovered API or dashboard
from an image whose source commit matches the resource commit.

First run all local gates and preview the Git/backend-visible sync:

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
git diff --check

mainsequence project sync --path . \
  --message "Enhance the real market-data tutorial" \
  --dry-run
```

Only when the preview contains this tutorial and no unrelated work, run the same command without
`--dry-run`. It updates the Project version, lock/export, commit, backend-owned tag, and remote
branch.

Create and record a ready image from that pushed commit:

```bash
mainsequence project images create --path .
```

Create one daily Job for the root dependency tree:

```bash
mainsequence project jobs create \
  --name "MainSequence SDK Tutorial - Market Pipeline Update" \
  --execution-path scripts/market_pipeline_launcher.py \
  --related-image-uid <IMAGE_UID> \
  --schedule-type interval \
  --schedule-every 1 \
  --schedule-period days \
  --schedule-recurring
```

Trigger it once and inspect its terminal result and sanitized logs:

```bash
mainsequence project jobs run <JOB_UID>
mainsequence project jobs runs list <JOB_UID>
mainsequence project jobs runs logs <JOB_RUN_UID> \
  --poll-interval 10 \
  --max-wait-seconds 900
```

List resources at the remote branch head, then release the API and dashboard from the same image.
The two final flags are deliberate: repository events may rotate the API, while the dashboard
stays on this selected image until someone performs an explicit manual change.

```bash
mainsequence project project_resource list --path .

mainsequence project project_resource create_fastapi \
  --path . \
  --resource-uid <FASTAPI_RESOURCE_UID> \
  --related-image-uid <IMAGE_UID> \
  --automatic-deployment

mainsequence project project_resource create_dashboard \
  --path . \
  --resource-uid <DASHBOARD_RESOURCE_UID> \
  --related-image-uid <IMAGE_UID> \
  --no-automatic-deployment
```

Release creation performs the first deployment. It does not yet prove repository automation.
`--automatic-deployment` persists the FastAPI master switch and the backend creates its default
branch-aware tag policy. For `main`, that policy accepts the backend's stable SemVer tag. A future
`mainsequence project sync` asks the backend for the correct tag, pushes the exact commit and tag,
and lets the signed repository event create a new DeploymentRun with source `repository_event`.

The backend then reconciles the FastAPI resource at that full commit, builds or reuses the matching
image, and rotates the existing release. It does not deploy the Organization Environment. Because
the dashboard was created with `--no-automatic-deployment`, the same repository event must not
rotate it.

Do not combine a successful Job from an older commit with API or dashboard evidence from a newer
one. The pushed commit, image provenance, Job, project resources, and releases must describe one
revision.

Checkpoint proof: one JobRun succeeds, both resources are discovered, the image and resources
share the same commit, each release answers from that revision, the FastAPI release reports
`automatic_deployment=true`, and the dashboard reports `automatic_deployment=false`.

## Checkpoint 10 — compare development and production

Now use a second ProjectBranch to see the difference between code branches and Organization
Environments. This is still one logical Project. The platform owns the mapping:

```text
main branch        → production Organization Environment
development branch → development Organization Environment
```

The Organization administrator must already have created the non-production environment with
required branch exactly `development`. The `development` ProjectBranch must also be registered for
this Project. You do not enter an environment UID anywhere.

At the backend revision used to write this tutorial, automatic creation of an unknown
ProjectBranch from its first signed push is designed but not deployed. If the next command cannot
resolve `development`, stop and report that platform provisioning blocker. Do not call a raw API,
copy a UID, or silently fall back to production.

Switch to the prepared branch and verify that this same checkout resolves a different
ProjectBranch:

```bash
git switch development
mainsequence project current --debug
git status --short --branch
```

The Project UID remains `6ef49578-7630-45a9-b968-5f00fb8f1ff9`; the Git branch and ProjectBranch UID
change. In the platform ProjectBranch detail, the read-only Organization Environment name must be
the non-production environment configured for exact branch `development`. That read-only field is
proof of backend assignment, not an input.

### Build independent development data

Repeat checkpoints 3 and 4 on `development`:

```bash
uv run --env-file .env mainsequence migrations upgrade \
  --provider mainsequence_sdk_tutorial.migrations:migration \
  head

uv run --env-file .env python scripts/seed_instruments.py
uv run --env-file .env python scripts/market_pipeline_launcher.py
uv run --env-file .env python scripts/inspect_market_data.py
```

The identifiers have not changed. The branch context has. Platform-managed MetaTables with those
identifiers belong to the development branch's environment, so these rows are independent from the
production rows. Creating a branch never copies tables, history, Secrets, Constants, Jobs,
releases, or data from another environment.

### Create only the development API release

Publish a development revision, create its image, and list the resources discovered at that exact
commit:

```bash
mainsequence project sync --path . \
  --message "Prepare the development tutorial API" \
  --dry-run

mainsequence project sync --path . \
  --message "Prepare the development tutorial API"

mainsequence project images create --path .
mainsequence project project_resource list --path .
```

Create the branch-owned FastAPI release with automation enabled:

```bash
mainsequence project project_resource create_fastapi \
  --path . \
  --resource-uid <DEVELOPMENT_FASTAPI_RESOURCE_UID> \
  --related-image-uid <DEVELOPMENT_IMAGE_UID> \
  --automatic-deployment
```

Do not create another dashboard release. The one manual dashboard from `main` can consume either
API URL, which makes it a useful comparison tool.

Open the development FastAPI URL and inspect:

```bash
curl <DEVELOPMENT_FASTAPI_URL>/deployment-context
curl '<DEVELOPMENT_FASTAPI_URL>/market/latest?symbol=SPY'
```

The first response must say `repository_branch: development`,
`context_source: backend-derived`, and `DEVELOPMENT PREVIEW`. The second reads the development
environment's published data. Neither request supplies an environment selector.

### Prove that the API follows Git automatically

Creating a release with automation enabled proves configuration, not an automatic rotation. Make
one later development sync. Even if the product source is unchanged, `project sync` advances the
Project package version, requests the backend's branch-qualified tag, commits, and pushes both:

```bash
mainsequence project sync --path . \
  --message "Verify automatic development API deployment" \
  --dry-run

mainsequence project sync --path . \
  --message "Verify automatic development API deployment"

git rev-parse HEAD
```

Wait for repository processing to finish, then inspect the platform's DeploymentRun for the
development FastAPI release. It must have:

- source `repository_event`;
- the exact full commit printed by `git rev-parse HEAD`;
- a successful terminal state;
- the development FastAPI release as its target.

Refresh `<DEVELOPMENT_FASTAPI_URL>/deployment-context` and the market query. They must still answer
from `development`. No dashboard DeploymentRun should exist for this repository event, because the
dashboard's automatic-deployment switch is off.

### Compare both experiences in one dashboard

In the main dashboard, enter the main FastAPI URL. It shows `PRODUCTION`. Then enter the development
FastAPI URL. The same dashboard shows the highlighted `DEVELOPMENT PREVIEW` banner and reads the
development dataset. This is a visible comparison of two ProjectBranches and two derived
environments without duplicating the Project or the consumer.

Return the checkout to `main` when the comparison is complete:

```bash
git switch main
mainsequence project current --debug
```

Moving code from `development` to `main` is an ordinary reviewed Git promotion. It does not copy
data or configuration between environments. After an approved merge, the already-enabled main
FastAPI release can follow the eligible main repository event; the dashboard remains manual.

You should now be able to explain the whole product without code:

1. The instrument MetaTable gives SPY, QQQ, and IWM stable governed identities.
2. `DailyMarketBar` obtains completed real observations and publishes one row per day and symbol.
3. `DailyMarketMetric` declares the bars as a dependency and measures returns and volatility.
4. FastAPI reads the two published tables and returns exact pinned Command Center contracts.
5. Command Center and one manual Streamlit dashboard consume that same API.
6. Each Git branch resolves to its own backend-assigned environment and branch-owned resources.
7. Eligible repository events rotate only the automatic FastAPI releases and record exact-commit
   DeploymentRuns.

Safe repetition means rerunning migration, seed, and DataNodes without inventing duplicate
identities or rows. Safe cleanup means removing only temporary permission grants and disposable
releases created for the exercise. Published historical data and migration history are retained by
default; deleting them is a separate governed maintenance decision, not a casual tutorial reset.

When this tutorial is maintained, the agent must refresh evidence at five independent gates:

- **data truth:** a live no-key source still works and the recorded fixture remains attributable;
- **measurement truth:** formulas, warm-up, grain, and incremental behavior still agree;
- **API truth:** pinned discovery and response schemas still validate and Command Center executes
  them in direct mode;
- **delivery truth:** both API releases are automatic, the dashboard is manual, and a later eligible
  event produces the expected successful FastAPI DeploymentRun only;
- **beginner truth:** a new learner can understand why each object exists, what changed, and how the
  result connects to the next checkpoint.

Checkpoint proof: you can compare main and development in one dashboard, trace each response to its
ProjectBranch, explain why the environment was derived rather than selected, identify which release
followed Git automatically, and state why passing tests alone does not prove that the live source,
platform, deployment, or beginner experience is current.
