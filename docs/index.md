# Build one real market-data product with Main Sequence and MetaTables

This is one tutorial with one outcome. You will publish real daily market bars for three familiar
exchange-traded funds, measure their returns and volatility, expose the published data through a
FastAPI contract understood by Command Center, and use the human identity supplied by Main Sequence
to personalize the application without building a login system.

You do not need to be a software developer or a finance specialist. Every checkpoint explains the
idea before the command and tells you what the result means.

You will use two Python libraries together. `mainsequence` connects your code to the Main Sequence
platform: identity, repository branches, Jobs, releases, and agents. `mainsequence-metatable`
provides the `metatables` Python imports and command-line tool: table contracts, migrations,
incremental producers, and readers. Think of the first as **where and when the application runs**,
and the second as **how its data is stored and used**. Installing both is already declared in
this repository; `uv sync` installs their locked, compatible versions.

## Before you begin

You need the supported `mainsequence` CLI, `uv`, and your own registered Python CodeRepository
with the tutorial files, a branch you can push to, and permission to create its data and runtime
resources. Use a unique name in your Organization, for example `etf-lab-ana`. Run every command
from the repository root. Start locally; only publish to an Environment you may use.

The live source is Yahoo Finance through `yfinance`. It requires no API key and is appropriate for
this educational exercise, but it is not a promised production feed. Provider availability and
data usage remain subject to Yahoo's terms. Ordinary code tests use the recorded fixture in
`tests/fixtures/` and never substitute for the live tutorial run.

Never display, paste, or commit `.env`. It holds the backend address used by local SDK commands.
Your login session is not stored there: the `mainsequence` CLI keeps it in your operating
system's credential store. `.env` does not select the CodeRepository or branch; Git is the
source identity.

## Checkpoint 0 — understand the CodeRepository and its skills

A Main Sequence **CodeRepository** is more than a Python folder. It connects one source repository to a
CodeRepositoryBranch, its backend-assigned Organization Environment, executable images,
Jobs, and released applications.

The data catalog is a separate MetaTables API. Its selected **DataSource** is the database that
contains catalog records and application rows. A platform Environment and a MetaTables DataSource
are different things; knowing the Git branch does not choose that database.

If you use a coding agent, install its guidance locally after you have installed the locked
packages and signed in. Your checkout contains three version records, not the generated guidance.
From the root of your checkout, run:

```bash
uv run mainsequence code-repository update-agent-skills --path .
uv run mainsequence code-repository update-platform-skills --path .
uv run ms-tau skills sync --path .
uv run metatables copy-metatables-skills --path .
```

These files help your coding agent understand your installation. Keep them on your computer.
Here is what you will find after setup:

- `AGENTS.md` holds this CodeRepository's short developer rules. The longer maintainer rules live in
  the [maintainer guide](maintainers.md). The two deployed Agents share `.tau/AGENTS.md` and each loads its own instructions from `.tau/system_prompts/`.
- `.agents/skills/mainsequence/` contains the SDK-owned Main Sequence procedures for CodeRepository
  execution, FastAPI releases, Jobs, access control, A2A, and maintenance. Its `PINNED_FROM.txt`
  records the SDK version that supplied them.
- `.agents/skills/mainsequence_platform/` holds the platform-owned procedures, such as
  Organization Environments, Command Center connections, and CodeRepository workflows. A
  signed-in platform refresh installs them, and its own `PINNED_FROM.txt` records the platform
  resources that were retrieved.
- `.agents/skills/ms_tau_sdk/` contains the development procedures shipped by the exact Tau SDK
  version locked by this CodeRepository. Its own `PINNED_FROM.txt` records that version.
- `.agents/skills/metatables/` contains the version-matched MetaTables procedures for local
  development, table contracts, application migrations, incremental producers/readers, and
  upgrading older applications. Its own `PINNED_FROM.txt` records the `mainsequence-metatable`
  version that supplied them.

This matters because a general coding agent should not guess how a TimeIndexTableUpdater is
configured, where a
FastAPI release is discovered, which identity belongs to a CodeRepositoryBranch, or what Command Center
expects on the wire. The CodeRepository-local skills route the agent to the current supported contract
before it changes code or platform state. In this CodeRepository, for example:

- `metatables/metatables-concept-names` helps you name what **one row means**, independently
  of where it is stored. We use it when naming an ETF and its daily measurements.
- `metatables/metatables-table-discovery` helps you find existing data before creating a table.
- `metatables/metatables-hosted-requests` explains how the client waits for a sleeping service
  and how the API distinguishes a timeout from a successful read with no rows.
- `metatables/metatables-time-index-table-updates` governs the producer and transformation;
- `metatables/metatables-meta-tables` and `metatables-migrations` govern table contracts;
- `metatables/metatables-local-development` explains how to verify the actual data connection;
- `mainsequence/application_surfaces/api_surfaces` governs FastAPI discovery and release;
- the platform's Command Center skill explains the connection lifecycle;
- the platform's CodeRepository workflow skill governs what each push deploys and the access each
  running component declares.

The skills do not turn business logic into magic and do not contain credentials. CodeRepository-specific
facts still live in this repository. The skills explain how to implement those facts safely.

Inspect the current pin:

```bash
mainsequence --version
sed -n '1,80p' .agents/skills/mainsequence/PINNED_FROM.txt
```

When you intentionally upgrade the SDK, `mainsequence code-repository update-sdk --path .` upgrades the SDK and then copies the new version's own guidance into the skills.
`mainsequence code-repository update-agent-skills --path .` copies only the guidance, without
signing in. `update-platform-skills` needs a signed-in session because it retrieves the
platform-owned guidance. No command edits `AGENTS.md`: since SDK 9.0.24 the SDK's instructions
ship only in its skills, and this CodeRepository owns `AGENTS.md` entirely. The Tau command is
separate because Tau owns its runtime implementation details and versions them with
`ms-tau-sdk`. MetaTables copies its own guidance separately because it owns table behavior and
releases independently of the platform SDK. None of these commands grants credentials or deploys
an Agent; they only place the current instructions in the checkout for a coding agent to read.

Do not refresh the skills on every run when their `pinned_version` already matches the
installed package.

Checkpoint proof: you can explain that CodeRepository skills give an agent current implementation and
platform guidance, while this repository owns the actual market product and its tutorial.

## Checkpoint 1 — identify your repository

Confirm the authenticated user and the CodeRepository detected from this checkout:

```bash
mainsequence user
mainsequence code-repository current --debug
git status --short --branch
git remote get-url origin
```

Note your **CodeRepository UID**, **Git Repository**, **Git Branch** and **CodeRepositoryBranch UID**.
The first UID identifies your whole repository. The second identifies just this branch.
Check that the Git address matches your own remote and the Branch Status says `resolved`.
The folder on disk can have an extra suffix; use the name you registered in Main Sequence.
Here is the reference repository as an example, not a set of values to copy:

```text
CodeRepository name: mainsequence-sdk-tutorial
CodeRepository UID: 6ef49578-7630-45a9-b968-5f00fb8f1ff9
Repository: mainsequence-projects/mainsequence-sdk-tutorial
Branch: main
```

### Give your copy its own tables and names

Before your **first migration or push**, open `src/mainsequence_sdk_tutorial/contracts.py`.
Set just `CODE_REPOSITORY_NAME` to your exact registered name. For example:

```python
CODE_REPOSITORY_NAME = "etf-lab-ana"
```

Save it, then run:

```bash
uv run python -m mainsequence_sdk_tutorial.repository_setup --write
git diff
```

The command looks up the registered name using the UID from this checkout. If they differ, it
stops and shows the registered name. Check the checkout before correcting the setting.
When they match, it labels your Jobs and Agents in the local workflow and Helper card.
It prints the repository, branch, namespace and five tables with their concept names.
It does not publish anything.

Imagine two learners each storing a table called `asset`. How do you know which one to read?
The **namespace** is the part of the address that identifies the collection. For a repository
named `etf-lab-ana`, the namespace is `etf_lab_ana`. On PostgreSQL it is a database schema:
`etf_lab_ana.asset`. Local SQLite uses one file and stores the same table as
`etf_lab_ana__asset`. You write the short table name once; the client handles the difference.
Use the exact namespace printed by setup, especially for long or unusual repository names.

Use **the same name on both branches**. Keep it after the first migration: changing it points
the application at a new set of tables rather than moving your existing data.

The branch implies its backend-assigned Organization Environment. Application code must not ask a
learner to provide an `organization_environment_uid`.

If authentication has expired, use the supported login flow and then renew the saved session
without printing a token. The session lives in your operating system's credential store, not in
this checkout's `.env`:

```bash
mainsequence refresh-token
```

Checkpoint proof: the CLI reports your repository and branch, the setup command confirms
`CODE_REPOSITORY_NAME` matches, and you can identify your changes in `git diff`.

## Checkpoint 2 — inspect one connected product

Install the declared dependencies and run the local code checks. These checks catch source errors;
they do not prove that the live platform works:

```bash
uv sync
uv run pytest
uv run ruff check .
```

This tutorial has two release channels. The `main` branch uses stable versions of the
`mainsequence` library and the `ms-tau-sdk` agent library. The `development` branch uses
published development builds of both, so it can test upcoming behavior before the stable
tutorial adopts it. The dependency names in `pyproject.toml` stay the same, and each branch pins
its own exact versions there; its `uv.lock` and `requirements.txt` record the complete
environment its deployments install. A development build has `.dev` in its version. MetaTables is separately locked to a compatible
published release; allowing prereleases never overrides its SDK compatibility requirements.
The release-channel check runs with the ordinary
code tests and catches a branch that resolves the wrong kind of release.

The flow is deliberately connected:

```text
Yahoo Finance
    │ real completed OHLCV bars for SPY, QQQ, IWM
    ▼
DailyMarketBar updater ──writes──> daily_market_bar TimeIndexMetaTable
    │ explicit dependency
    ▼
DailyMarketMetric updater ──writes──> daily_market_metric TimeIndexMetaTable
    │ governed reads by namespace and table name
    ▼
FastAPI ──tabular contract──> Command Center and other authorized API clients
    │
    └──trusted request user──> user_profile MetaTable──> personalized response
```

The important files are:

| File | Beginner meaning |
|---|---|
| `src/mainsequence_sdk_tutorial/contracts.py` | One source for CodeRepository, table, Job, release, and Command Center identities |
| `src/mainsequence_sdk_tutorial/models.py` | The governed instrument, market-bar, measurement, and application-profile table contracts |
| `src/mainsequence_sdk_tutorial/migrations/` | The ordered database changes; applied history is never rewritten |
| `src/mainsequence_sdk_tutorial/market_data.py` | The source updater and the small Yahoo provider boundary |
| `src/mainsequence_sdk_tutorial/market_metrics.py` | The transformation updater and understandable measurements |
| `src/mainsequence_sdk_tutorial/command_center_api.py` | Exact Command Center discovery and tabular response construction |
| `src/mainsequence_sdk_tutorial/user_profiles.py` | Scoped reads and updates for the calling user's application preferences |
| `contracts/command-center-sdk/` | Wire schemas shared by the two tutorials |
| `api/tutorial_api/main.py` | Thin HTTP routes over the published data |
| `tests/fixtures/` | Recorded real observations that keep ordinary code checks deterministic |

The three instruments are SPY, QQQ, and IWM. They track different parts of the US equity market,
so their prices and measurements have a real interpretation. Nothing in the pipeline generates a
random price.

Checkpoint proof: the local code checks pass, and you can point from the external source through
both updaters to the API and Command Center. The maintenance evaluation still requires live backend
evidence for the corresponding platform behavior.

## Checkpoint 3 — migrate and seed the data contracts

A Python model describes a table; a migration creates the physical structure and coordinates its
governed MetaTable registration.

### Start the data service locally

This branch pins `mainsequence-metatable` `0.1.103`; its Environment needs a compatible MetaTables
service. The `metatables` client and the local API it starts come from that one installed
package. The [design contract](design-contract.md) records the published versions tested together.

First learn against a local database, not shared application data. From this checkout:

```bash
uv run metatables init --local
uv run metatables serve --local
```

Keep that terminal running. The installed package starts the MetaTables API; no separate source
checkout or container image is needed. The checked-in `configuration.yaml` enables local
development. Your application's models and migration files stay in this tutorial package.

Your laptop runs one local MetaTables API, just as it keeps one local database. If you already
started it from another checkout or project, `serve --local` prints
`MetaTables API already running:` with that API's address and exits instead of starting a second
one; keep using the running API. Its launcher keeps a private connection file in your local
MetaTables storage folder, and every checkout's `--local` commands find the API through it.
Committing or switching branches never requires restarting it.

In a second terminal in the same checkout:

```bash
uv run metatables --local runtime status
uv run metatables --local runtime initialize
uv run metatables --local runtime status
```

Before initialization, a fresh catalog reports `migration_required`. Afterwards, require
`local_mode: true`, `dialect: sqlite`, an active DataSource, and bootstrap status `ready`.
Initialization creates the service's own catalog. Starting the service alone does not do that.
The `--local` flag selects the running local API through that private connection; it does not
itself prove that the service is still using SQLite, so always read the reported runtime state
first.

The launcher manages its private token. Do not paste tokens into commands, publish its connection
file, or point the Main Sequence SDK at the MetaTables URL. The SDK still supplies your platform
identity. The tutorial's `mainsequence-tutorial-data --local` commands verify the actual SQLite
binding before data operations and fail rather than falling back to a hosted service.

### Run the application's migrations from the client

There are two different pieces to set up. The initialization above creates MetaTables' own
system tables: its catalog, grants, and update records. The next command creates **this
application's** tables: instruments, market observations, measurements, and user preferences.

A migration is a reviewed set of instructions for changing database structure. Alembic keeps a
version record so it knows which instructions have already run. Here, the MetaTables client loads
those instructions from this tutorial's Python package and runs them in your application process.
The API authorizes the connection to its selected DataSource, reserves the catalog entries,
and checks the finished tables. The application then reads and writes ordinary data through the
API, as before.

`mainsequence_sdk_tutorial.migrations:migration` means “load the object named `migration`
from this application's `mainsequence_sdk_tutorial.migrations` module.” This provider selects
the tutorial models, revision files, and separate version table. It is an application Python
reference, not a database address or a branch selector.

Revision `0001` is retained as immutable history. Revision `0002` adds the real market-bar and
derived-metric tables. Revision `0003` adds one relational profile row per tutorial user. Apply the
current head from the application checkout:

```bash
uv run metatables --local migrations upgrade \
  --provider mainsequence_sdk_tutorial.migrations:migration
uv run metatables --local migrations current \
  --provider mainsequence_sdk_tutorial.migrations:migration
uv run metatables --local migrations upgrade \
  --provider mainsequence_sdk_tutorial.migrations:migration
```

Seed the instrument master twice:

```bash
uv run mainsequence-tutorial-data --local seed
uv run mainsequence-tutorial-data --local seed
```

The first upgrade runs the application revisions and finalizes their table bindings. `current`
shows `0003`; the second upgrade finds the same head and leaves the existing tables and rows
intact. This is safe repetition, not a second installation. Neither the application migration
nor the service's catalog initialization seeds market prices.

Every migration command in this checkpoint carries `--local`, so it changes only your local SQLite
database. You never run `metatables migrations upgrade` or `downgrade` against a hosted
environment. Hosted databases are migrated by a Job in the deployment workflow, which you meet in
Checkpoint 8: each push runs it from the new version's image before the API and both Agents go online.

The same client operation is available in Python:

```python
from metatables import configure_local_client, upgrade_application

configure_local_client()
result = upgrade_application("mainsequence_sdk_tutorial.migrations:migration")
print(result["revision"], result["migrated"])
```

The tutorial wraps it as `uv run mainsequence-tutorial-data --local migrate` with the provider
identity kept in its own code. The wrapper refuses to run without `--local`, because only the
deployment's migration Job migrates a hosted database.

Run migrations deliberately, one process at a time for this provider and database. A migration
connection uses the database login supplied by the environment operator; that login must have
the required schema-changing permissions. The API admits the migration only for a caller whose
MetaTables role allows it (`editor` on the namespace or its tables), but that check does not
sandbox the migration code. Keep connection material private. To evolve the application later,
add and review a new revision rather than changing `0001`, `0002`, or `0003`.
Downgrade is a potentially destructive schema operation, not the next beginner exercise.

The seed operation inserts SPY, QQQ, and IWM or refreshes their names. It compiles SQLAlchemy
statements for the API's reported dialect, binds values rather than inserting them into SQL text,
and checks that each table belongs to the active DataSource. The second call proves that the
natural symbol identity prevents duplicates.

### Find a table by what it means

Suppose you want to graph the price of SPY. Start with a question: **what does one row
represent?** This is called the table's *grain*. A fund, a daily price observation and a
calculated return are three different things, even if all three mention SPY.

The table's address tells Python where to look. Its **concept name** tells people and
tools what they found. In `src/mainsequence_sdk_tutorial/models.py` the two declarations are
`__tablename__` and `__metatable_concept_name__`. The reference copy uses these names:

| Short name | Concept | One row means |
|---|---|---|
| `asset` | Tutorial ETF | One fund, such as SPY |
| `daily_market_bar` | Tutorial Daily Market Bar | One fund's prices and volume on one trading day |
| `daily_market_metric` | Tutorial Daily Market Measurement | One fund's returns and volatility on one trading day |
| `user_profile` | Tutorial User Profile | One person's saved choices |
| `daily_price` | Tutorial Daily Price | One historical close from the original lesson; no longer updated |

A learner's copy prefixes its concepts with its own repository name. The three
price and measurement models link to `asset` by `asset_identifier`. A **foreign key**
means that a price must belong to a real fund in our list. Those links also tell Auto
Ontology how the concepts relate when that optional service is available. You can search
by column with MetaTables alone.

Use your own namespace from checkpoint 1 in place of `mainsequence_sdk_tutorial`:

```bash
uv run metatables --local meta-table list --filter namespace=mainsequence_sdk_tutorial
```

Which table contains a price adjusted for dividends and splits? Open `uv run python`,
then ask the catalog for a column name and print just its meaning and units:

```python
from metatables import MetaTable, configure_local_client, get_runtime_context
from mainsequence_sdk_tutorial.contracts import METATABLE_NAMESPACE

configure_local_client()
source = get_runtime_context().data_source
matches = MetaTable.column_search(
    "adjusted_close", namespace=METATABLE_NAMESPACE, data_source__uid=source["uid"]
)
for table in matches["results"]:
    for column in table.columns:
        if column.name == "adjusted_close":
            print(table.concept_name, column.description, sep=": ")
```

In the reference copy you should see:

> Tutorial Daily Market Bar: Closing price in USD adjusted for distributions and splits.

If nothing prints, check the selected data source, namespace and read access before
creating another table. Type `exit()` to return to your terminal. For the full metadata
you can also run `uv run metatables --local time-index-table column-search adjusted_close --filter namespace=mainsequence_sdk_tutorial`.

At this point the tables exist, but only the fund list has
been seeded. The next checkpoint supplies prices. The separate `alembic_version` ledger
records the revision; it is not a sixth business concept.

The profile table is not a second copy of the platform user account. Main Sequence owns account
identity. This CodeRepository owns only the preferences its application needs: explanation level,
preferred symbol, and preferred metric. The public user UID connects those responsibilities.

Checkpoint proof: the migration reports revision `0003`, the column search locates the
market bar, and repeated seeding returns the same three symbols.

## Checkpoint 4 — run the source and transformation together

Run the root of the dependency tree:

```bash
uv run mainsequence-tutorial-data --local update
```

This one command first reapplies the same idempotent instrument seed from Checkpoint 3, then
performs two ordered updates:

1. The seed ensures SPY, QQQ, and IWM exist before rows can reference them. This makes scheduled
   runs and API-triggered runs safe in a newly provisioned environment; it does not create
   duplicate instruments.
2. `DailyMarketBar` downloads completed daily observations from Yahoo and publishes open, high,
   low, close, adjusted close, and volume.
3. `DailyMarketMetric` reads that published dependency and calculates three measurements.

Both classes are `TimeIndexTableUpdater`s from the independent `metatables` package.
The name separates the update process from the
table it writes: `DailyMarketBar` and `DailyMarketMetric` decide how to obtain or calculate new
rows, while `DailyMarketBarStorage` and `DailyMarketMetricStorage` define the durable table shapes.
Each updater receives its table through `output_table`. Moving the implementation to the new
package preserves these table identities and applied revisions; the Alembic head remains `0003`.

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
uv run mainsequence-tutorial-data --local update
```

On the same day it may report no new rows. The source requests only days after its recorded
progress, and the transformation emits only measurements after its own progress. A weekend or
market holiday can also produce no new completed session. Empty incremental output is safe; a
duplicate `(time_index, asset_identifier)` is not.

Checkpoint proof: both market tables resolve, measurements exist after their warm-up,
and a second run does not duplicate the row grain.

## Checkpoint 5 — inspect and share the published product

Read both datasets using their namespace and table names:

```bash
uv run mainsequence-tutorial-data --local read
```

This script is a consumer. It reads the stored measurements instead of recalculating
them. Here is how `consumers.py` finds a published table; try it in `uv run python`:

```python
from metatables import TimeIndexTableRef, configure_local_client, get_runtime_context
from mainsequence_sdk_tutorial.models import DailyMarketMetricStorage

configure_local_client()
model = DailyMarketMetricStorage.__table__
measurements = TimeIndexTableRef.from_physical_identity(
    schema=model.schema, table_name=model.name,
    data_source_uid=str(get_runtime_context().data_source["uid"]),
)
print(measurements.get_df_between_dates(dimension_filters={"asset_identifier": ["SPY"]}).tail(3))
```

Look for three recent trading days for SPY. Read `daily_return` as a fraction:
`0.01` means 1%. The same code works with the namespace on PostgreSQL and the joined
name on SQLite. The table address is separate from the stable `source.id` the API sends
to the dashboard.

MetaTables shares data through **roles**, granted to a person, a Team of people or a code
repository branch on a namespace or on one table. Each role includes the one before it:

| Role | What it adds |
|---|---|
| `metadata_viewer` | See the table's description, schema and lineage, but no rows |
| `data_viewer` | Read, query and export rows |
| `data_writer` | Insert, update and delete rows |
| `editor` | Change, migrate and delete the table and run its updaters |
| `owner` | Decide who has access |

For the permission exercise, select one authorized non-production test user. Give that user
`data_viewer` on the **derived metric MetaTable**, check what it allows, and remove only the
binding you added:

```bash
uv run python
```

In that Python session, use the public MetaTables role operations:

```python
from metatables import configure_local_client, MetaTable
from mainsequence_sdk_tutorial.models import DailyMarketMetricStorage

configure_local_client()
model = DailyMarketMetricStorage.__table__
table = MetaTable.get(namespace=model.schema, physical_table_name=model.name)
before = table.get_access()
# Replace this with the verified test user's public UID, not an invented identity.
test_user_uid = "<TEST_USER_UID>"
table.grant_role(test_user_uid, "data_viewer")
print(table.get_access())
for action in ("tables.get_data", "tables.update_data"):
    print(action, table.explain(action, user_uid=test_user_uid)["allowed"])
# Revoke only the binding this exercise created; preserve existing bindings.
table.revoke_role(test_user_uid)
```

Inspect `before` first. If this user already has a binding on this table, choose another
authorized test user: granting a role replaces the user's current binding on that table.
`explain` must report `tables.get_data` allowed and `tables.update_data` refused: the user can
read the measurements but not change them. Platform identity comes from Main Sequence; MetaTables
enforces the roles, in this local SQLite runtime as in a hosted one. You may grant here because
the person running a local API administers its runtime.

Sharing applies to the published table, not to the Python class that produced it. A role on the
namespace of your repository would apply to every tutorial table, including tables added
later; this exercise binds one table only. Never guess a user UID and never remove a binding you
did not create.

Checkpoint proof: the inspection script shows real OHLCV rows plus derived measurements, and the
temporary `data_viewer` binding is visible, allows reading and refuses writing before it is
removed.

## Checkpoint 6 — expose the product for Command Center

The API is not an arbitrary JSON example. It implements two exact wire contracts vendored from
Command Center SDK commit `14bddb3ed97bebecb4d25a832fa705f2b8e610ec`:

- `command-center.adapter_from_api.discovery@v1` describes the provider and its operations;
- `core.tabular_frame@v1` defines every query response body.

This is where the CodeRepository skills matter in practice. The FastAPI skill routes an agent to the
platform's `api/**/main.py` discovery convention. The Command Center skills and pinned SDK contract
tell it to expose a well-known discovery document and exact row-oriented tabular bodies. Without
that context, an API can be perfectly valid FastAPI and still be unusable by Command Center.

Start the API:

```bash
uv run mainsequence-tutorial-data --local serve-api
```

The API answers only a signed-in caller, on your laptop too; [a later section of this
checkpoint](#see-how-the-same-api-becomes-personal) explains how it checks. In another terminal,
keep a short-lived access token from your saved session in a shell variable.
`mainsequence auth token` prints one for local tools such as `curl`, and `$(...)` hands it to the
variable without showing it on screen:

```bash
TOKEN="$(uv run mainsequence auth token)"
```

Send it with each request to inspect the API boundaries:

```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/health
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/deployment-context
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/.well-known/command-center/connection-contract
curl -H "Authorization: Bearer $TOKEN" 'http://127.0.0.1:8001/market/bars?symbol=SPY&max_rows=5'
curl -H "Authorization: Bearer $TOKEN" 'http://127.0.0.1:8001/market/metrics?symbol=SPY&max_rows=5'
curl -H "Authorization: Bearer $TOKEN" 'http://127.0.0.1:8001/market/latest?symbol=SPY'
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/market/refresh/status
```

The token lasts a few minutes. When a request that worked starts to answer `401`, run the
`TOKEN=` line again. A request without the header also answers `401`, with the detail
`Authenticated request user could not be resolved.` That means the API refused a caller it could
not identify, not that the API is broken. Never print the variable or paste its value anywhere. It
is for your local API only; the released API in Checkpoint 8 admits requests with a credential that
Main Sequence binds to that release.

`/health` proves only that the API process can answer; its text says so. The three `/market/...`
routes prove that the process can read the connected MetaTables data. Their bodies already contain
`status`, `columns`, `rows`, `fields`, and metadata in the canonical contract. Command Center does
not extract or repair arbitrary JSON.

### Decide who can read and who can run a Job

Signing in answers **who are you?** The application still has to decide **what
may you do?** This is role-based access control (RBAC). In this example the
role comes from membership in an actual Main Sequence Team. No role is stored
in a browser or in the person's editable preferences.

On your laptop the market commands above return **503 membership_unavailable**:
local login proves identity, but the SDK needs a signed hosted HTTP request
to check Teams. Test the data locally with the earlier table readers. For
the market responses below, use the deployed application in Checkpoint 8.

Before deploying your own copy, for each branch:

1. In Command Center create two dedicated Teams, Tutorial Market Viewers and
   Tutorial Market Operators, using distinct names for each environment.
   The creator starts in both. Use the public Team UIDs, not their names,
   for `TUTORIAL_MARKET_VIEWER_TEAM` and `TUTORIAL_MARKET_OPERATOR_TEAM`
   under the API's workflow `spec.env_vars`. Replace the reference UIDs.
   Do not give these Teams access to the underlying database or Job.
2. In that branch's Environment create a Secret named `TUTORIAL_JOB_WATCH_KEY`
   with an independent, randomly generated value of at least 32 bytes.
   The API's workflow grants it `value_reader` on this Secret only. Never
   put its value in Git, a Vite variable or chat.
3. Give learners the necessary platform access to the site and API separately.
   A link is not a permission. Open **My access** in the site. Its data comes
   from the `authorization` section of `GET /me/`.

The policy in `authorization.py` asks the SDK for exactly two memberships:

```python
person = User.get_requester() or User.get_logged_user()
memberships = person.in_teams([viewer, operator], max_age_seconds=0)
```

The verified requester is used for delegated tools, never combined with
the agent. The documentation Helper has no delegation and cannot read
restricted observations on your behalf. The briefing tool needs the
requester's read permission. Neither tool starts a Job.

| Membership | What happens in the deployed site |
|---|---|
| Neither | Own profile and simulated prices still work. Market calls return 403. |
| Viewer | Read charts and Job status. Even empty or stale reads cannot start a Job. |
| Operator | All viewer actions plus manual and automatic market updates. |

Even an organization administrator needs the appropriate membership.
The API checks each request; an unavailable lookup is a 503, not a 403.
To test revocation, remove only your test account's Operator membership,
keep Viewer, and choose **Refresh permissions**. Charts should still work,
but a direct refresh POST must now return 403. Restore the membership after
the exercise. Never test by editing someone else's access.

### Let an API request ask for fresh data

For an Operator, the three market queries do more than read rows. They inspect the newest required observation. If
it is missing or strictly more than one day old, the API asks Main Sequence to run the existing
Market Pipeline Update Job for this branch. Look for your repository's name in the Job list.

This does **not** move the Yahoo request or calculation into FastAPI. The API only starts a
JobRun—the platform record for one attempt—and the Job executes the same reusable updater
pipeline already used by the daily schedule. For that deployed flow, the API and Job must connect
to the intended initialized hosted MetaTables runtime. The local SQLite lesson is not a database
that a deployed Job can reach, and requesting a Job does not promote local rows to hosted storage.

Look at `meta.refresh` in any market response:

```json
{
  "data_state": "empty",
  "refresh_state": "started",
  "trigger": "query",
  "job_run_status": "PENDING",
  "stale_after_seconds": 86400,
  "served_stale_data": false,
  "message": "The API started the existing tutorial market Job for this branch."
}
```

Price bars are dated at midnight UTC. At 09:00 UTC on Wednesday, Tuesday’s completed bar is already 33 hours old. That can mean `stale` even if Wednesday’s market has not closed. Check the last trading date as well as the JobRun status.

The API returns existing stale rows while their update runs. If no rows exist yet, it returns
`status: "loading"`. Repeating the query while the JobRun is pending or running returns
`already_running` and the same active JobRun UID instead of deliberately creating another run.
After a recent successful update, the API waits one day before trying again; that matters on
weekends and market holidays, when the newest valid market date remains old even though the Job
worked. A recent failure gets a ten-minute cooldown so every reader does not repeat it.

You can also request an update explicitly through `POST /market/refresh`. FastAPI generates that
operation from the same OpenAPI contract another application can call. A browser cannot attach
your token to an ordinary page visit, so the local `http://127.0.0.1:8001/docs` page answers `401`.
Read the generated contract with the token instead and find `/market/refresh` under `paths`:

```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/openapi.json
```

Do not execute the POST against your local API. It records you, the caller resolved from your
token, as the requester, and it asks Main Sequence to start this branch's real market Job. You run
and watch that platform work in Checkpoint 8, through the released API.

After Checkpoint 8 releases the API, use an authenticated platform connection to call
`POST /market/refresh`, followed by `GET /market/refresh/status`. The companion Vite site does this through the Command Center SDK. For a programmatic client, ask Main Sequence for this release's runtime
access, wait for permission to send the request, and use the returned URL and credential together.
The credential belongs to that release; the local `$TOKEN` above is not its replacement.

The POST deliberately requests a run even when data is fresh, while still reusing an active run.
The status route reads the latest JobRun and never starts one. Together, these routes demonstrate
the platform's open API architecture: FastAPI's generated documentation, `curl`, Command Center,
or another authorized program can invoke the same CodeRepository capability.

Starting an update, watching the work, and reading its results are three separate steps. The POST
and status route do not download market tables: you can request an update even when those tables
cannot currently be read. Their `data_state` is `unknown` and `latest_observation_at` is `null`.
That means “we have not checked the rows,” not “the table is empty” or “the update failed.”
After the JobRun succeeds, query `GET /market/latest` to check the actual observations. A successful
JobRun does not, on its own, prove that a later data query works or that a market has traded today.
If the platform cannot inspect or start the Job, the response explains the problem with an
`action` of `failed` or `unavailable` and an `error_code`; do not show that as a successful start.

### Watch that JobRun through a WebSocket

An HTTP request is like asking one question and receiving one answer. A WebSocket keeps one line
open so the server can send another message when something changes. The tutorial uses that line to
follow the real JobRun you just started; it does not invent a stream of random prices.

Take the public `job_run_uid` returned by `POST /market/refresh`. The same FastAPI application also
has this route:

```text
/ws/market-refresh/<JOB_RUN_UID>
```

This route is not shown in `/docs`. OpenAPI describes HTTP requests and responses, but it does not
describe FastAPI WebSocket routes or their message sequence. That is why the event contract is
written here.

A browser cannot put its normal platform credential in a WebSocket header. Before connecting, the
signed-in application asks Main Sequence for a short-lived, one-time ticket:

```text
POST /api/v1/resource-releases/<FASTAPI_RELEASE_UID>/websocket-ticket/

{
  "origin": "<ORIGIN_FROM_STATIC_RELEASE_PUBLIC_URL>",
  "path": "/ws/market-refresh/<JOB_RUN_UID>"
}
```

The platform response supplies the complete `websocket_url` and a `subprotocol`. Use both returned
values exactly; do not build the release hostname yourself. The browser opens the WebSocket
offering two subprotocols, in this order: the returned `subprotocol`, then the fixed platform value
`mainsequence.ws-bridge.v1`. The platform refuses a ticket handshake without that second value.
When the route selects no subprotocol of its own, the opened socket reports
`mainsequence.ws-bridge.v1` as its protocol. The ticket is bound to this release, Origin, path,
signed-in user, and session, and it works only once. It never belongs in the URL, query string,
application event, or log.

The tutorial includes a small client that performs that exchange without exposing the ticket. Run
it from the checkout for the branch you are testing, using the JobRun UID returned by the refresh
POST and the exact deployed static-site Origin allowed by the workflow:

```bash
uv run mainsequence-tutorial-watch-refresh <JOB_RUN_UID> \
  --origin <ORIGIN_FROM_STATIC_RELEASE_PUBLIC_URL>
```

The client discovers this branch's FastAPI release, asks the control plane for the one-time ticket,
opens the returned URL with the returned subprotocol and the platform bridge value, and prints only
the application events. It does not accept a release UID, branch UID, Environment UID, user UID,
ticket, or credential from the learner.

The first frame is a `watch.challenge` with a random nonce, not job data.
The client sends a signed HTTP `POST /market/refresh/{job_run_uid}/watch/{nonce}`.
The API checks `market.status` and returns a short-lived proof. The client
immediately sends it as the socket's first reply, without saving or logging it.
This second step matters: the SDK cannot check Teams inside a WebSocket.
The proof expires after 45 seconds and only admits this user, socket, branch
and run. The server independently checks Job ownership. An admitted watch
lasts at most four minutes; membership changes apply at the next admission.

After authorization, the first JobRun message looks like this:

```json
{
  "event": "connection.ready",
  "viewer": {
    "uid": "<PUBLIC_USER_UID>",
    "username": "<OPTIONAL_USERNAME>"
  },
  "data_state": "unknown",
  "job_name": "MainSequence SDK Tutorial - Market Pipeline Update",
  "job_run": {
    "uid": "<JOB_RUN_UID>",
    "status": "PENDING",
    "execution_start": null,
    "execution_end": null,
    "response_status": null,
    "triggered_by": "manual",
    "commit_hash": "<EXACT_COMMIT>"
  },
  "latest_observation_at": null,
  "repository_branch": "development",
  "message": "The WebSocket is connected and is watching this branch-owned market JobRun.",
  "stale_after_seconds": 86400
}
```

The API then sends `market_refresh.status` only when the run changes between active states. It
sends `market_refresh.finished` and closes normally when the run becomes `SUCCEEDED`, `FAILED`,
`ABORTED`, or `UNKNOWN`. The tutorial watch is deliberately bounded to four minutes. If work is
still active, `market_refresh.watch_window_elapsed` explains that the client should reconnect with
a new ticket. Deployments can also disconnect a healthy WebSocket, so reconnecting is normal
client behavior rather than evidence that the Job failed.

These events observe the JobRun, not the tables. Even a `SUCCEEDED` event keeps
`data_state: "unknown"`; a separate data query checks the rows. This keeps the watch useful when
a table read is slow or unavailable.

Main Sequence authenticates the connection: its gateway validates and consumes the ticket and
forwards the human the ticket belongs to. The API's request identity binds that human for as long
as the connection stays open, and the route reads it with the same `User.get_logged_user()` call
the HTTP routes use. A connection that arrives without that identity is closed before the route
runs. The route never parses credentials. It also verifies that the requested public JobRun
belongs to this API's branch-owned tutorial Job; a JobRun from another branch is rejected.

This WebSocket is an application-owned operational contract, not a Command Center tabular-frame
contract and not a general platform event bus. It sends small status messages, while the market
rows still come from the ordinary `/market/...` HTTP queries.

### Start and stop a live simulated-price view

The JobRun example is server-to-browser observation: the browser watches real platform work that
already exists. The API also exposes `/ws/random-walk` to teach the other half of WebSockets: the
browser can send a small command while the connection is open, and the API can answer continuously.

This second example is a **simulation**, not market data. It starts at `100.00`, adds a small random
change every half-second, is not associated with SPY, QQQ, or IWM, and is never saved to a
MetaTable. Its purpose is to make the message flow visible without pretending that an external
market feed is producing real-time prices.

The signed-in browser asks the platform for a fresh ticket bound to the same FastAPI release, its
own exact Origin, and this path:

```text
/ws/random-walk
```

After the connection opens, `random_walk.ready` includes the trusted viewer, current repository
branch, interval, safety limit, and initial simulated price. To begin, the browser sends:

```json
{"action": "start"}
```

The API acknowledges with `random_walk.started` and then sends `random_walk.point` events like:

```json
{
  "event": "random_walk.point",
  "viewer": {"uid": "<PUBLIC_USER_UID>", "username": "<OPTIONAL_USERNAME>"},
  "repository_branch": "development",
  "status": "running",
  "message": "A new simulated price is available.",
  "interval_ms": 500,
  "max_points": 600,
  "point": {
    "sequence": 1,
    "simulated_price": 100.35,
    "change": 0.35,
    "observed_at": "2026-09-13T12:00:00Z"
  }
}
```

Keep the received points in sequence order. Draw `simulated_price` against `sequence` in a line
graph, and show the same observations in a table with the newest row first. The first table row and
the graph's last point therefore show the same latest simulated price; they are two views of one
event list, not two data sources.

The Stop button sends:

```json
{"action": "stop"}
```

The API replies with `random_walk.stopped` and closes normally. A new Start action needs a new
connection and a new one-time ticket. If the learner leaves it running, the server stops after 600
points—five minutes—so one forgotten tutorial tab cannot stream forever. Only `start` and `stop` are
valid; extra fields are rejected instead of being silently ignored.

An application can also name its own message format with a WebSocket subprotocol. This route's is
`tutorial.random-walk.v1`. Offer it after the ticket's `subprotocol` and
`mainsequence.ws-bridge.v1`; when the connection opens, the browser's `socket.protocol` is
`tutorial.random-walk.v1`, which tells the page it is talking to the format it expects. Without
that offer the stream is identical and `socket.protocol` is `mainsequence.ws-bridge.v1`.

This route reads the connection's human with the same `User.get_logged_user()` call and uses the
same branch resolution as the JobRun route. The browser never sends a user, branch, Environment,
credential, ticket, random seed, symbol, or price in its application messages.

The API never accepts a CodeRepositoryBranch or Environment selector. When Uvicorn runs inside a
registered CodeRepository worktree, the SDK reads the Git remote, attached branch, and exact commit,
resolves that source to its registered CodeRepositoryBranch, and derives the Environment from the branch.
Outside a registered Git worktree it refuses to invent a branch and tells you to run
`scripts/market_pipeline_launcher.py` from the CodeRepository. Use the released API to exercise the real
JobRun flow. The released route receives the signed-in human from Main Sequence; you never submit
a user UID, Job UID, branch UID, Environment UID, or credential.

`/deployment-context` is different: it is a read-only teaching diagnostic. The SDK treats Git as
the source identity: repository, attached branch, and exact commit resolve one registered
CodeRepositoryBranch, and that CodeRepositoryBranch owns one Organization Environment. A process outside a
registered Git worktree says `local-unassigned`. The released runtime uses the same Git-native
resolution and explains the result:

```json
{
  "context_source": "git-native",
  "repository_branch": "development",
  "code_repository": {"uid": "<LOGICAL_CODE_REPOSITORY_UID>"},
  "code_repository_branch": {
    "uid": "<DEVELOPMENT_CODE_REPOSITORY_BRANCH_UID>",
    "repository_branch": "development"
  },
  "organization_environment": {
    "uid": "<DEVELOPMENT_ENVIRONMENT_UID>",
    "name": "development",
    "required_repository_branch": "development",
    "is_production": false,
    "assignment": "derived-from-code-repository-branch",
    "resolution_status": "resolved"
  },
  "experience": {"label": "DEVELOPMENT PREVIEW"}
}
```

These are public diagnostic identities, not credentials. The route accepts no input and cannot
select another branch or Environment. If the Git source is not registered, the response says
`git-unregistered`; if the branch has no Environment, it says `unavailable` instead of inventing
one.

The local browser-facing contract declares no secret fields. The API process uses the CodeRepository SDK
session from `.env`; those credentials are never sent to the browser.

### See how the same API becomes personal

Main Sequence already knows which signed-in human made a request. The tutorial does not add a
login screen and it does not ask the user to type a UID. Instead, the application asks the Main
Sequence SDK to check every request. `api/tutorial_api/main.py` does that with one call, right
where it creates the application, and each route that needs the caller asks for it:

```python
from fastapi import FastAPI
from mainsequence.client import User
from mainsequence.server.fastapi import install_request_identity

app = FastAPI(title="MainSequence tutorial market API")
install_request_identity(app)


@app.get("/me/")
def get_my_tutorial_profile():
    user = User.get_logged_user()
    ...
```

`install_request_identity(app)` runs once. From then on no route code runs until the caller is
known, and `User.get_logged_user()` returns that caller: a public `uid` and an optional
`username`. How the SDK knows the caller depends on where the API runs:

| Where the API runs | What proves who is calling |
|---|---|
| Released by Main Sequence | The gateway checks the release credential. Main Sequence then signs a caller assertion: a short-lived statement of who is calling, valid only for this release and its Environment. The SDK checks that signature. The assertion names no username, so `username` is `null`. |
| Your laptop, in this checkpoint | The request's own `Authorization: Bearer` token. The SDK asks the Main Sequence backend named by `MAINSEQUENCE_ENDPOINT` whose token it is. |

A request without valid proof is answered with `401` before any route code runs. The API never
uses its own SDK session or an identity header as a substitute caller. The platform launcher, which starts the released API, refuses to serve an application that has not
installed this check.

There is no numeric user ID. The UID describes the human making this request, not the release
owner, CodeRepositoryBranch, runtime credential, or Organization Environment.

The personalized area uses that UID to join trusted platform identity to a small application-owned
profile in the API's connected MetaTables DataSource. First read it through `GET /me/`, locally with
the token from earlier in this checkpoint:

```bash
curl -H "Authorization: Bearer $TOKEN" http://127.0.0.1:8001/me/
```

A new user receives documented defaults without a row being created:

```json
{
  "identity": {
    "uid": "<PUBLIC_USER_UID>",
    "username": "<OPTIONAL_USERNAME>",
    "source": "Main Sequence authenticated request context"
  },
  "application_profile": {
    "status": "defaults",
    "preferences": {
      "experience_level": "beginner",
      "preferred_symbol": "SPY",
      "preferred_metric": "realized_volatility_20d"
    },
    "updated_at": null
  }
}
```

Then replace the application preferences through `PUT /me/profile` with this JSON body:

```json
{
  "experience_level": "comfortable",
  "preferred_symbol": "QQQ",
  "preferred_metric": "return_20d"
}
```

Locally, send it with the same token:

```bash
curl -X PUT -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  --data '{"experience_level": "comfortable", "preferred_symbol": "QQQ", "preferred_metric": "return_20d"}' \
  http://127.0.0.1:8001/me/profile
```

The body intentionally contains no `user_uid`, CodeRepositoryBranch UID, or Environment UID. The route
takes the human UID from `User.get_logged_user()`; the independent table client resolves the
profile in its configured DataSource. One user cannot choose another user's profile or database
by changing JSON. It inserts the row the first time and updates the same row later. A
following `GET /me/` shows `status: "saved"`, suggests `/market/latest?symbol=QQQ`, focuses on
`return_20d`, and uses the requested explanation level.

The three allowed symbols match the real instruments already used by the tutorial. The allowed
metrics match measurements this product actually publishes. This is a small but real example of
customizing an application per user rather than merely printing an identity.

Every route except an `OPTIONS` preflight needs that proof, released or local: `/market/...`,
`/me/...`, the discovery document, `/health`, and FastAPI's own `/docs` and `/openapi.json`. The
workflow declares no public route. Caller-supplied identity headers are never authentication
evidence: a released API takes the caller only from the signed assertion, and a local API refuses
a request whose `X-User-UID` names anyone other than the owner of its token.

The plain Uvicorn commands earlier in this checkpoint are local contract and data checks. They show
that the application resolves its caller and keeps each caller's preferences apart; they do not
prove the released transport, which Checkpoint 8 checks. Before the workflow file has been pushed
and applied, local refresh metadata can also report `job_not_configured`; that is an honest
description of this checkpoint's current platform state. Exercise `/market/refresh` through the
released platform route. The tutorial never invents a token, accepts a UID in request JSON, or
reads identity headers in its own code.

Checkpoint proof: discovery lists `listMarketBars`, `listMarketMetrics`, and
`latestMarketSnapshot`, every declared query returns `core.tabular_frame@v1` with refresh metadata,
the generated OpenAPI exposes explicit refresh and status operations while both documented
WebSockets are deliberately absent from OpenAPI, the local deployment
diagnostic makes no false claim about a deployed Environment, the released diagnostic resolves and
cross-checks the exact CodeRepositoryBranch and Organization Environment, and the personalized area
derives the UID from the verified caller, saves valid preferences, and rejects caller-supplied
identity or Environment selection. A request without a token answers `401` before any route runs.
After release, separate authenticated ticket cycles prove the JobRun status stream and the
simulated ready/start/point/stop flow; local route tests do not satisfy that live proof.

### Is the chart empty or did the read fail?

Imagine opening the dashboard after a quiet weekend. The hosted MetaTables service
may be asleep. The API asks for the data **once**. The SDK handles waking the service
and waiting within the request's time limit. There is no separate wake button.

| What the API returned | What it means | What to do |
|---|---|---|
| A successful read with zero rows | The query finished but found no observations | Check the symbol, dates and last JobRun. |
| 503 · `dependency_starting` | The platform confirmed that MetaTables is starting | Wait for the suggested delay, then try the read again. |
| 503 · `dependency_checking` | Readiness could not be confirmed | Check service status. A 503 alone does not prove a wake. |
| 504 · `read_timeout` | The read ran out of time | Try the read again later. This does not mean you need a new market Job. |

When saving preferences, a lost response can mean the change already happened. If you see
`write_outcome_unknown`, reload `GET /me/` to check your saved choices before saving again.

## Checkpoint 7 — use the API in Command Center

A graph is another way to read the same measurements you inspected in Checkpoint 6.
The companion **Command Center SDK tutorial** is a Vite site. Open it inside Command Center
in the same Environment as your API. If you are publishing your own copy for the first time,
complete Checkpoint 8 first, then return here.

1. Choose SPY and adjusted close. Compare the latest date and price with the API response.
   Switch to the 20-session return. The units change from dollars to a percentage.
2. Request a refresh. The site asks the API to start or reuse a market JobRun and follows
   that run over a WebSocket. Compare the run identifier with the one in the Jobs view.
   A successful update on a market holiday can leave the last trading date unchanged.
3. Start the simulated stream. Watch the chart and newest table row change together, then
   stop it. Switch back to SPY: these simulated ticks never change the published bars.

The site workflow resolves the API by repository and key in its own Environment. In your
companion site's workflow, use your API repository's name from checkpoint 1 in place of
the example `mainsequence-sdk-tutorial` and keep the key `tutorial_api`. The browser uses the Command Center SDK for
authenticated HTTP and WebSocket access. The two tutorials agree on the shape of the
market responses through their checked-in schemas. A successful sign-in proves who you
are; matching dates, values and run identifiers show you are using the intended API.

Checkpoint proof: explain which graph reads stored observations and which uses temporary
ticks. Compare the latest real measurement in the site and API for the same instrument.

## Checkpoint 8 — put one tested version online

The goal of this checkpoint is simple: take the exact code you tested and make it runnable on the
platform.

Before the commands, meet the objects involved:

| Platform term | Plain-language meaning |
|---|---|
| Git commit | A saved snapshot of the CodeRepository files |
| Image | A packaged, runnable copy of one saved snapshot |
| Job | The instructions for what to run and when to run it |
| JobRun | The record of one attempt to follow those instructions |
| Migration Job | A Job that brings the hosted tables up to date before a new version goes online |
| Release | A stable online home for an API |
| Automatic deployment | Permission for a release to follow a later eligible Git update without being rebuilt manually |

These objects stay separate so you can answer practical questions: Which code is online? Did the
daily update run? Did it succeed? Did the API move to a newer version?

### Find your Jobs and Agents

Before publishing, check that the names in your workflow and Helper card match your checkout:

```bash
uv run python -m mainsequence_sdk_tutorial.repository_setup
```

In the Organization's lists, look for your repository's name next to **Migrations**,
**Market Pipeline Update**, **Tutorial Helper** and **Market Briefing Assistant**. For example,
`etf-lab-ana · Migrations` and `etf-lab-sam · Migrations` are different Jobs. The reference
repository keeps the original labels shown in the examples below.

The name helps you find the right row. The workflow path and resource keys connect the steps
to the right resources. Keep those keys unchanged. The setup command with `--write` updates
the workflow name, both Job labels, the Briefing Assistant's inline card and the Helper's
`.agents/agent_card.json`. Commit both files along with `contracts.py`. The API uses that
same market Job name and checks the exact branch before starting a run.

### Give each running component the access it needs

There are two people to keep apart: **you**, the signed-in person using the API, and a
**workload User**, the platform identity used by a running program. The API can display your
name and save your preferences, while its workload User asks the platform to run the market Job.
Seeing your own profile does not automatically give that program permission to run a Job.

The workflow records those permissions beside the component that needs them. This is part of the
saved application design, so the same permissions can be checked again on each push. Each entry
names a **policy**: a named set of permissions on one kind of object, such as `reader` on a branch
or `runner` on a Job.

```yaml
- key: tutorial_api
  kind: fastapi
  access:
    branch: reader
    branches:
    - repository: MetaTables
      policy: reader
    resources:
    - key: tutorial-market-pipeline-job
      policy: runner
  spec:
    mcp_enabled: true
    source_path: api/tutorial_api/main.py
```

`access` sits beside `spec`, not inside it. Each entry asks for the smallest policy the code
needs:

- `branch: reader` lets the API see its own CodeRepositoryBranch, which it resolves from Git to
  describe where it runs and to find its own market Job.
- The `MetaTables` entry, `reader` on that repository's branch in the same Organization
  Environment, lets its workload find and reach the MetaTables service.
- `runner` on `tutorial-market-pipeline-job` lets it find that one Job, read its runs and start a
  run. It cannot change or delete the Job, and it gets nothing else on the branch. That is all
  the API does with the Job (`src/mainsequence_sdk_tutorial/market_refresh.py`).

`mcp_enabled: true` says that the API also serves MCP tools, which checkpoint 10 explains. The
pipeline and migration Jobs declare the same branch and MetaTables entries. Each Agent
declares `reader` on its own branch and `user` on the tutorial API, the policy that lets it call
that application's MCP tools. The API declares nothing for the Helper, because no API code reads
it: an entry the code never uses is access nobody needs.

The Environment comes from the branch; `MetaTables` must be the actual, case-sensitive repository
name available there. Separately, that service resolves the **DataSource**, the storage holding
the table rows. Permission to reach a service neither selects a different database nor grants
permission to every table operation. Verify the active DataSource and the permitted operations.

The person publishing the change must be allowed to grant the declared access. If the platform
reports `declared_access_not_granted`, read the named entry and its reason: for example, a missing
repository in this Environment is `not_found`. Correct the entry or obtain the access, then
publish again. Repeating the push does not create permission. Removing an entry on a later push
removes the grant managed by that declaration, and lowering an entry to a smaller policy lowers
its grant.

Declare a workload's access here rather than granting it from code. A running Job, API or Agent
never gives another workload access: the platform refuses that call. When a workload needs
something the workflow cannot declare, a person who manages it grants it.

### Why the released API updates automatically

The FastAPI service is the shared doorway to the data. After a tested update is published, the
branch-owned API should follow that saved branch version automatically instead of requiring a
separate deployment command.

So the rule is:

```text
Main FastAPI release → follows every pushed main update automatically
Development FastAPI  → follows every pushed development update automatically
```

### Save and publish the tested code

First run all local gates:

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
git diff --check
```

Publishing is ordinary Git. The next commands change Git: `git commit` saves a snapshot of the
files you staged, and `git push` sends that snapshot to the shared repository, which starts a
deployment:

```bash
git status --short
git add <the files you changed>
git commit -m "Enhance the real market-data tutorial"
git push
```

`git status --short` lists every changed file. Stage only the files that belong to this change,
and never stage `.env`. There is no separate release command: the workflow files under
`.mainsequence/workflows/` decide what each push deploys, and this tutorial's file deploys every
push.

You may also meet `mainsequence code-repository sync`. It publishes nothing. Run it only after you
change the dependencies in `pyproject.toml`: it refreshes `uv.lock`, your local environment, and
the `requirements.txt` file that deployments install (`uv lock`, `uv sync`, then
`uv export --locked --no-dev --no-hashes`). It does not change the version, commit, tag, or push;
you commit and push the refreshed files yourself.

### Schedule the market pipeline

The market tables do not fill themselves merely because the API is deployed. The CodeRepository workflow
therefore declares one recurring Job beside the releases:

```yaml
- key: tutorial-market-pipeline-job
  kind: job
  access:
    branch: reader
    branches:
    - repository: MetaTables
      policy: reader
  spec:
    name: MainSequence SDK Tutorial - Market Pipeline Update
    description: Fetches daily market data and derives the tutorial's 20-session analytics.
    execution_path: scripts/market_pipeline_launcher.py
    automatic_redeployment:
      enabled: true
      tag_regex: null
    task_schedule:
      schedule:
        type: crontab
        expression: '0 6 * * *'
        timezone: UTC
```

`description` is human-facing metadata for operators. It explains what the Job does in platform views, but it does not change the execution path, schedule, compute resources, or automatic redeployment behavior.

The explicit `timezone: UTC` keeps `06:00` tied to the same worldwide clock time instead of the
server's local timezone. At 06:00 UTC each day, the Job asks Yahoo Finance for completed daily bars and then derives the
20-session measurements. A new environment needs at least 21 adjusted-close observations per
symbol before it can calculate a 20-session return and volatility. Until that first backfill runs,
a chart may correctly say that it does not have enough observations.

The backend applies this declaration for the exact pushed CodeRepositoryBranch and builds or selects that
commit's verified image. Do not create an untracked schedule manually or paste an image UID into
the workflow.

A declared schedule is not proof that the data exists. The workflow's `populate_market` step
runs this same Job after the migration succeeds and before the API goes online. Inspect that
JobRun and its sanitized logs; do not create another first-fill run or wait for 06:00 UTC:

```bash
mainsequence code-repository jobs runs list <JOB_UID>
mainsequence code-repository jobs runs logs <JOB_RUN_UID> \
  --poll-interval 10 \
  --max-wait-seconds 900
```

One successful JobRun means this particular attempt completed. A failed run is still useful: it
keeps the error and logs so you can investigate instead of creating a duplicate Job.

The released API provides the same operational loop without accepting infrastructure identifiers.
Open its `/docs`, execute `POST /market/refresh`, copy the returned public `job_run_uid`, and poll
`GET /market/refresh/status`. The human request starts the action, but the released API's trusted
runtime context limits Job discovery to its own CodeRepositoryBranch. A later market query should report
`refresh_state: "not_needed"` when the newest observation is recent, or
`refresh_state: "recently_succeeded"` when the market is closed and the newest completed session
is still old. In both cases it must reuse the successful run instead of starting another one.

Now repeat the observation through `/ws/market-refresh/<JOB_RUN_UID>` using a fresh platform ticket
for that exact path and browser Origin. The first event must name the signed-in viewer, the expected
repository branch, and the same JobRun UID returned by the POST. Observe the terminal event and
normal close. The HTTP status route and the WebSocket describe the same platform record: polling is
a sequence of client questions, while the WebSocket lets the API send a message when status changes.

Use another fresh ticket for `/ws/random-walk`. Confirm `random_walk.ready`, send `start`, display at
least one point in both the live line graph and recent-price table, then send `stop` and observe a
normal close. This proves bidirectional application messages independently of the real JobRun.

The daily schedule and the API action complement each other. The schedule keeps data current even
when nobody is reading it. Query-driven refresh repairs an empty or stale experience, and the POST
operation lets another authorized API client request the same update immediately.

### Declare the API release

List the API discovered in the saved CodeRepository version. The release configuration is
not a one-time command hidden in someone's terminal. It is saved with the CodeRepository in
`.mainsequence/workflows/tutorial-releases.yaml` so another learner, maintainer, or coding agent
can see the intended behavior before changing it:

```bash
mainsequence code-repository resources list --path .
```

Now open `.mainsequence/workflows/tutorial-releases.yaml` in your editor. The leading dot means
`.mainsequence` is a CodeRepository configuration folder; it is still ordinary version-controlled text.
You do not need to memorize every field. Start with the small automation block below.

Each branch version contains one application release declaration:

```yaml
- key: tutorial_api
  kind: fastapi
  access:
    branch: reader
    branches:
    - repository: MetaTables
      policy: reader
    resources:
    - key: tutorial-market-pipeline-job
      policy: runner
  spec:
    mcp_enabled: true
    source_path: api/tutorial_api/main.py
    min_scale: 0
    timeout_seconds: 600
    public_ingress: []
    cors_allowed_origins:
    - https://*.site-dev.main-sequence.app
    - https://*.site.main-sequence.app
    - https://*.site-dev-t-73bcdc5a.main-sequence.app
    automatic_deployment: true
    automatic_redeployment:
      enabled: true
      tag_regex: null
```

In plain language:

- `source_path` identifies the FastAPI entrypoint in this repository. The backend resolves its
  indexed resource for the exact pushed commit; the workflow never stores its generated UID.
- `timeout_seconds: 600` lets one request, including an open WebSocket, last up to ten minutes
  instead of the default 300 seconds.
- `enabled: true` opts the API release into repository-driven deployment.
- `tag_regex: null` means every commit pushed to that exact CodeRepositoryBranch is eligible.
- `cors_allowed_origins` lets browser JavaScript from any deployed development or production
  Main Sequence static-site UID hostname call the FastAPI release or open one of its WebSockets. It
  does not replace the release Bearer token or the one-time WebSocket ticket.

Open the matching static-site release and copy the origin (scheme and hostname) from its
`public_url`. Some installations include a tenant label in the domain. The first two
wildcards above do not match that label; the third covers this installation’s static sites.
Check the actual origin against the API policy and use that exact origin for both WebSocket
checks. A successful ticket for an example domain proves nothing about your site.

There is no separate WebSocket release and no `websocket_enabled` workflow field. The standard
FastAPI runtime serves HTTP and both WebSocket routes from this one resource, stable URL, image, and
Uvicorn process. One automatic DeploymentRun moves both route types to the same tested commit.

The full file records the repository source path, not a platform UID. Because deployment is
automatic, the backend resolves the exact-commit indexed resource, creates or reuses the durable
release target, and resolves or builds its image. The CodeRepositoryBranch already implies the
Organization Environment.

The backend turns the FastAPI origin policy into its reserved
`FASTAPI_CORS_ALLOW_ORIGINS` launcher setting. Do not reproduce that setting in workflow
`env_vars`, application authentication code, or CodeRepository-owned CORS middleware. The launcher
validates each wildcard as one complete leftmost hostname label and installs the runtime CORS
behavior automatically.

Do not copy a workflow from another branch and replace internal IDs by guesswork. When the file
must be created or changed, ask the CodeRepository coding agent to follow its
`code-repository-workflows` skill:
retrieve the live template for the exact CodeRepositoryBranch, edit the advertised version, and run the
backend's read-only workflow validator. Commit only when the response says `valid: true` with no
errors. The backend—not the learner—owns parsing and applying the declaration.

Pushing a valid workflow creates or updates what it declares, and each declaration owns what it
created. When a push of the branch's newest commit no longer declares a release or Job, because
its declaration or its whole file was removed, the platform deletes that release or Job. Renaming
the file or a `key` deletes the old one and creates a new one with a new UID and URL, so keep both
names stable. This tutorial renamed one key, once: the API's key changed from
`tutorial-fastapi-release` to `tutorial_api`, because it also names the helper's MCP tools and
such a name cannot contain hyphens. That change created a new API release with a new UID, URL,
and workload User, which is why a site names the API by repository and key, never by UID. An invalid file deletes nothing. A successful push also does
**not** prove that an automatic update works; you will prove that in checkpoint 9 with a later
eligible Git update and its DeploymentRun.

When that later update happens, the platform should do this:

```text
new tested Git version
        ↓
repository notification reaches Main Sequence
        ↓
automatic-deployment rules are checked
        ↓
matching image is built or reused
        ↓
the migration Job brings the hosted tables up to date
        ↓
the market Job fills prices and computes measurements
        ↓
the FastAPI release moves to the new version
        ↓
DeploymentRun keeps the receipt

each DeploymentRun records its exact target
```

A **DeploymentRun** is the receipt for one deployment attempt. It records which release was
targeted, which exact Git commit was selected, why the attempt started, and whether it succeeded.
The Organization Environment is not what gets deployed; only the branch-owned API release moves to
a newer code version.

### Read the deployment receipts before testing the application

One push starts a sequence, not one all-purpose success signal:

| Check | What it proves |
|---|---|
| Workflow validation | The declaration matches the platform's current schema |
| Repository processing | Main Sequence received the pushed commit, granted the declared access and applied its workflow |
| Image preparation | The runnable package contains that exact saved version |
| Migration JobRun | The hosted table schema is ready for that version |
| Release DeploymentRun and active revision | The API or an Agent moved to that version |
| Runtime access and application response | An authorized caller can use the activated service |
| Market-pipeline JobRun and table query | The observations and measurements actually exist |

Inspect the workflow's named steps and the JobRun or DeploymentRun each step references. A failed
`migrate` step prevents the API and both Agents deployment steps from running; diagnose that JobRun
before publishing another change. Schema migration does not fetch Yahoo observations:
`populate_market` supplies that separate proof before `deploy_api`. Its failure must block
the new API and both Agents rollout.

### Let an idle service sleep

The API and both Agents use `min_scale: 0`: the platform may stop their idle runtime and wake it when
someone asks to use it. This is the economical tutorial default. A successful deployment receipt
does not mean a process stays running forever.

Before a released HTTP request, the client asks Main Sequence for runtime access. If the result is
`waking`, wait for the backend's suggested delay and ask again, within a bounded wait. Send the
application request only when `can_request` is true, using the returned URL and its matching
credential without displaying or saving that credential. A denied or failed result is not a
successful wake-up. Browser clients use the platform connection; WebSocket clients still obtain
a fresh ticket for the exact route and Origin.

The API also sets `timeout_seconds: 600`. The platform ends a request, and an open WebSocket
counts as one, when that timeout elapses. Without the setting it ends after 300 seconds, exactly
when the five-minute simulated-price stream would send its last point; 600 seconds is the
platform's maximum. A WebSocket client still reconnects with a new ticket after that or after a
deployment.

Changing `min_scale` to `1` keeps at least one instance warm and incurs ongoing compute cost.
It changes idle behavior, not access rights, deployment success, or data freshness. If you choose
that trade-off, change the workflow, validate it, and publish it like any other saved setting.

Do not combine a successful Job from an older commit with API evidence from a newer
one. The pushed commit, image provenance, Job, CodeRepository resources, and releases must describe one
revision.

### Let the deployment migrate the hosted tables

In Checkpoint 3 you migrated your local database yourself. The hosted database is different: you
never run `metatables migrations upgrade` or `downgrade` against it, and neither does a coding
agent. The deployment migrates it with one more Job, declared in the same workflow file:

```yaml
- key: tutorial-migration-job
  kind: job
  spec:
    name: MainSequence SDK Tutorial - Migrations
    execution_path: scripts/migrate_tutorial.py
    automatic_redeployment:
      enabled: true
      tag_regex: null
```

`scripts/migrate_tutorial.py` is a few lines long. It calls the same `upgrade_application`
operation you used locally, for the one migration provider this repository owns, and prints one
line per provider, such as
`mainsequence_sdk_tutorial.migrations:migration: 0003 (already current) on <DATA_SOURCE_UID>`.

The `execution` section at the end of the workflow file sets the order:

```yaml
execution:
  steps:
    image:
      prepare_image: tutorial_api
    migrate:
      run_job: tutorial-migration-job
      image_from: image
      needs: [image]
    market_image:
      prepare_image: tutorial-market-pipeline-job
      needs: [migrate]
    populate_market:
      run_job: tutorial-market-pipeline-job
      image_from: market_image
      needs: [market_image]
    deploy_api:
      deploy: tutorial_api
      image_from: image
      needs: [populate_market]
    agent_image:
      prepare_image: tutorial-harness-agent
    deploy_agent:
      deploy: tutorial-harness-agent
      image_from: agent_image
      needs: [deploy_api, agent_image]
    briefing_image:
      prepare_image: tutorial-market-briefing-agent
    deploy_briefing:
      deploy: tutorial-market-briefing-agent
      image_from: briefing_image
      needs: [deploy_api, briefing_image]
```

In plain language:

- `image` packages the pushed commit.
- `migrate` runs the migration Job from that same package, so it applies exactly the revisions the
  new code ships with.
- `market_image` waits for `migrate`; `populate_market` then fetches prices and computes
  measurements using that verified image. A failed migration blocks both steps.
- `deploy_api` waits for `populate_market`, and both `deploy_agent` and `deploy_briefing` wait for the API. If migration
  or population fails, neither release moves, and a previously deployed version keeps serving.
- The two Agents use `agent_image` and `briefing_image` because each deployment must use an image
  step prepared for its own release.
- The market Job is part of this same sequence. Its daily schedule and API-triggered refresh
  reuse that Job; they do not create a second one.

Here, `prepare_image` means "verify the package is ready for this step". The platform may build
or reuse a shared package earlier, so this ordering does not promise that the physical image build
starts after migration. Maintainers must also verify when the Job's new image becomes available
to its schedule and API callers; those calls are separate from the workflow's first-fill run.

The migration runs on every push. When the database is already at the newest revision, it changes
nothing and reports `already current`. It never runs when the API starts: several copies of the
API could start at the same moment, and a failure there would not stop the rollout.

Every revision must keep working with the version that is still online, because that version keeps
serving while the new one rolls out, and after a failed rollout. Add tables and optional columns
first; remove or rename them in a later release. Redeploying an older version does not undo a
migration.

The migration Job, the API, and the pipeline Job all need the initialized MetaTables API in their
backend-assigned Organization Environment and its intended DataSource, following the copied
package connection skill. The Job runs this repository's revision files using the connection
authorized by that API and finalizes the resulting catalog bindings. The provider is installed in
the application image, not in the MetaTables service; the service needs no application-specific
provider configuration or redeploy.
Hosted discovery requires one visible deployment named `metatables` in the caller's resolved
Environment. A same-named API in another Environment is expected and is not a duplicate.
If none exists, deploy MetaTables in that Environment; if several exist within it, resolve
the duplicates before continuing. The client never falls back to another Environment.
`METATABLES_API_URL` is only a local loopback override; remove hosted overrides instead of
using one to bypass discovery. Never deploy a localhost URL or copy the private local connection
file into an image.

Use the matching MetaTables API release and confirm its runtime reports ready with no pending
system migrations before pushing. This branch now uses the `0.1.103` client; keep the
Environment's MetaTables API at that release or later. Since `0.1.93` the branch whose migration
Job registers the tables owns the namespace it creates. Package installation alone neither upgrades the
hosted service nor creates this application's tables.

**Upgrading an existing copy?** Stop before pushing if the hosted tables still live in
`public` with long prefixed names. The system upgrade prepares the catalog but does not
move those rows. Ask the database owner to verify the existing tables and migration ledger
before rollout. The fresh setup above is not a data transfer.

### How each workload gets its table roles

A role on a **namespace** applies to every table in that schema, including tables added
later. The reference repository uses `mainsequence_sdk_tutorial`. Two learners' repositories
can use the same short table names in different schemas. Two branches of one
repository use the same names. Their rows stay separate only with distinct DataSources.

**Nobody creates the namespace or grants a role for the tutorial to deploy.** The push does it:

1. The push applies the workflow file, which creates the Jobs, the API release, the Tutorial
   Helper, the Briefing Assistant and their workload Users before any step runs.
2. The `migrate` step registers the tutorial tables in your repository's namespace. When that
   namespace does not exist yet in the Environment, the registration creates it, and this
   repository branch owns it.
3. The branch's workloads hold `editor` on the namespace through the branch: the migration Job,
   the market Job, the API and both Agents, including any of them that is later renamed or
   recreated. The migration provider in `src/mainsequence_sdk_tutorial/migrations/__init__.py`
   also declares that role with `branch_access`, and each migration renews it.

The first push in a new Environment therefore runs the whole sequence: migrate, fill the market
tables, then deploy the API and both Agents.

| Workload | What it does with the tables |
|---|---|
| Migration Job | creates and evolves the tables |
| Market Job | runs both updaters, which needs `editor` on their output tables, and upserts the three instruments |
| FastAPI release | reads the published rows and saves each caller's preferences |
| Both Agents | No direct table role: they read market data through the API’s MCP tools |

A branch's role applies to every workload of the branch, so each of them holds `editor`.

People are separate. Managing the migration Job on the platform lets you manage the namespace's
access, but not use its tables: to read them in that Environment's MetaTables Admin, give yourself,
or a Team of people, a role on the namespace's **Access** panel. Never add a workload to a Team to
give it a role.

Workloads never grant roles. No Job, API or Agent can give itself or another workload a
MetaTables role, whatever it holds.

The workflow still declares `access.branches` with `repository: MetaTables` and `policy: reader`
for the Jobs and the API. That lets them discover and reach the data service; their roles let
them use the tutorial tables. A working deployment needs both.

If a new copy reports `namespace_access_required`, first check the name from checkpoint 1.
You may still be using the example name. Leave another learner's tables and access alone.
If you already migrated successfully, keep the original setting and investigate ownership.
The error means the namespace already exists and this branch
does not own it. With `owning_branch_uid` in the error, another application owns the name. Without
it, the namespace is older than branch ownership and has no owner MetaTables could record; an
owner of it, or an Organization admin, decides who gets it. `table_not_editable` means the Job
lacks `editor` on an existing table. A failed migration means the tables may not exist yet; it is
not a successful deployment with hidden data.

A database error such as `permission denied for table` is a different check:
the physical database login must have the permissions required by the migration.
Roles do not transfer an existing SQL table from an old database owner. Preserve the table and
its migration history, and have the database operator correct that ownership or privilege setup
before retrying the deployment. A table marked `reserved` is registered but not yet confirmed
ready to use.

After the push, find the migration Job and read the log of its latest run:

```bash
mainsequence code-repository jobs list --path .
mainsequence code-repository jobs runs list <MIGRATION_JOB_UID>
mainsequence code-repository jobs runs logs <JOB_RUN_UID>
```

The log line must name revision `0003` and the DataSource you expect. Verify that DataSource
independently of `/deployment-context`; branch assignment is not a database connection.
The API code and its profile MetaTable are one feature, which is why the API waits for the
migration: deploying the route without its table would leave preference reads and writes without
their governed storage.

Checkpoint proof: one API-triggered JobRun succeeds and a following query starts no new run. It
reports either `fresh/not_needed` or, across a closed-market gap, `stale/recently_succeeded` with
the explanation above. A fresh ticket opens the WebSocket for that JobRun, receives the authenticated
viewer and terminal status, and closes normally. A separate fresh ticket completes the simulated
ready/start/point/stop cycle and shows the same last point in a graph and table. The image, Job, and
single HTTP/WebSocket FastAPI
release point to the intended saved commit. The workflow passes backend validation and its
repository-event action succeeds. The migration Job's run for that commit succeeded and logged
revision `0003` before the API and both Agents deployed. The API says
`automatic_deployment=true`, and its successful DeploymentRun points to the expected commit.

## Checkpoint 9 — see the same CodeRepository in development and production

The goal is to see one CodeRepository participate safely in two Organization-wide operational partitions.

Think of the CodeRepository as one product with two branch-specific installations. The logical CodeRepository and
source repository are shared. Each CodeRepositoryBranch belongs to exactly one Organization Environment,
and its platform Jobs and releases remain branch-owned. Tables use a separate connection:
their catalog and rows belong to the selected MetaTables DataSource.

| Term | What it means here |
|---|---|
| CodeRepository | The complete market-data product |
| Git branch | A named line of code changes, such as `main` or `development` |
| CodeRepositoryBranch | Main Sequence's record for that exact Git branch and its runtime resources |
| Organization Environment | The platform's Organization-owned operational partition |
| MetaTables DataSource | The connected database containing table catalog records and rows |

The platform connects the rooms by exact branch name:

```text
main branch        → production Organization Environment
development branch → development Organization Environment
```

This assignment is automatic from the branch. You never type, copy, or send an Environment UID.
Application code also never chooses an Environment. The Environment is not owned by this CodeRepository:
compatible `main` branches from other CodeRepositories can participate in production, and compatible
`development` branches can participate in development.

### Before you switch branches

An Organization administrator must prepare the development Environment once with immutable
required branch `development`. After that, a signed push of the repository's `development` branch
creates the missing sibling CodeRepositoryBranch idempotently and reconciles its workflow. Git never
creates the Environment. If it is missing, the push is ignored with
`organization_environment_not_configured`; stop instead of pasting internal IDs or using
production as a substitute.

Compare the two prepared branches. If you started on `main`, switch to `development`
as shown. If you started on `development`, use `git switch main` for the comparison instead.
Bring the same `CODE_REPOSITORY_NAME` setting across before publishing either branch.

```bash
git switch development
mainsequence code-repository current --debug
uv run python -m mainsequence_sdk_tutorial.repository_setup --write
git status --short --branch
```

Expected result:

- the CodeRepository UID and Git address match **your** notes from checkpoint 1;
- the Git branch matches the one you switched to;
- the CodeRepositoryBranch UID is different, because the platform keeps separate records for the two
  branches;
- the platform shows the Environment assigned to that branch as read-only information.

That last item is something you confirm, not something you enter.

### Build independent development data

Use a second checkout for `development`, and give it a local API and database of its own. The
local MetaTables runtime is one SQLite file and one API per laptop: every checkout and branch uses
the same ones unless `METATABLES_LOCAL_STORAGE_DIR` names another storage folder. That folder holds
the API's private connection file as well as the default database, so the variable decides which
API a `--local` command reaches, not only which file a new API opens. In the development checkout,
start a second local API with its own folder and port:

```bash
export METATABLES_LOCAL_STORAGE_DIR="$HOME/.local/share/metatables-tutorial-development"
uv run metatables init --local
uv run metatables serve --local --port 18574 --no-open-browser
```

Without the variable, `serve --local` works with the default folder that your `main` checkout
uses: it prints `MetaTables API already running` and exits when `main`'s API is up, and otherwise
starts the default API itself.

Set the variable before this checkout's API starts for the first time. When you initialize the
runtime, the API writes down which file it uses, in the checkout's private `.local/` folder, and
reopens that same file on every restart, even if the variable later changes.

Keep that terminal open. Export the same variable in every terminal you use for the development
checkout, including one that restarts its API: without it, a `--local` command reaches the API of
the default folder, the one your `main` checkout uses, or fails when that API is not running. In
another terminal in the same development checkout, with the variable exported, initialize and
migrate the API as in checkpoint 3, then run `mainsequence-tutorial-data --local seed`,
`mainsequence-tutorial-data --local update`, and `mainsequence-tutorial-data --local read`.
`uv run metatables --local runtime status` must report a different DataSource UID in each
checkout. Switching branches in one checkout, or opening a second checkout without its own
storage folder, is not evidence of separate databases.

The table names stay the same because the product still means the same thing. Each MetaTable belongs
to the selected DataSource. For hosted installations, configure distinct DataSources for main and
development and verify their public UIDs differ before claiming isolation.

For example, development can publish today's SPY row while production still contains yesterday's
row. Updating development does not alter production. This is useful because a learner can test the
full pipeline without treating production data as a scratchpad.

Creating a branch does not copy tables, history, Secrets, Constants, Jobs, releases, or data. Each
working area starts with only the resources explicitly created there.

### Declare the development runtime targets

Commit and push the tested development files. The push lets the development workflow build the
exact image, run the migration Job against the development database, and then deploy each
automatic target:

```bash
git status --short
git add <the files you changed>
git commit -m "Prepare the development tutorial API"
git push

mainsequence code-repository resources list --path .
```

Open `.mainsequence/workflows/tutorial-releases.yaml` in your editor. On this branch it declares
the scheduled market Job, the migration Job, the FastAPI release, and both tutorial Agents,
with the same `execution` order as `main`.

The FastAPI part of the `development` workflow contains this release intent:

```yaml
- key: tutorial_api
  kind: fastapi
  spec:
    source_path: api/tutorial_api/main.py
    cors_allowed_origins:
    - https://*.site-dev.main-sequence.app
    - https://*.site.main-sequence.app
    - https://*.site-dev-t-73bcdc5a.main-sequence.app
    automatic_deployment: true
    automatic_redeployment:
      enabled: true
```

The two origin patterns let browser JavaScript from any deployed Main Sequence static site in the
development or production site domain call this FastAPI release. They do not make the API public:
the browser still needs the short-lived delegated credential supplied by the platform. The backend
turns this release policy into runtime CORS configuration on deployment, so do not add custom CORS
middleware or put `FASTAPI_CORS_ALLOW_ORIGINS` in workflow `env_vars`.

The complete declaration records the development API entrypoint without copying a generated
resource or release UID into Git. Because automatic deployment is enabled, the backend resolves
the exact-commit indexed resource and builds the verified development image for each eligible
pushed commit. Repository processing creates or updates the development FastAPI release with the
automatic-redeployment policy that this branch's workflow file declares.

Use the authenticated platform connection for the development API to inspect
`GET /deployment-context` and `GET /market/latest?symbol=SPY`. Its runtime-access URL and
credential must belong to that development release, not the main release. Wait for a sleeping
runtime to become available before comparing responses.

The first response should contain the important parts below:

```json
{
  "context_source": "git-native",
  "repository_branch": "development",
  "code_repository": {"uid": "<SAME_LOGICAL_CODE_REPOSITORY_UID>"},
  "code_repository_branch": {
    "uid": "<DEVELOPMENT_CODE_REPOSITORY_BRANCH_UID>",
    "repository_branch": "development"
  },
  "organization_environment": {
    "uid": "<DEVELOPMENT_ENVIRONMENT_UID>",
    "required_repository_branch": "development",
    "is_production": false,
    "resolution_status": "resolved"
  },
  "experience": {"label": "DEVELOPMENT PREVIEW"}
}
```

This means the running API resolved its CodeRepositoryBranch from the immutable Git source in the image,
then derived the exact Environment through that persisted CodeRepositoryBranch. Neither request selects
an Organization Environment. These diagnostics do not prove the MetaTables connection; verify
the two DataSources separately.

### Prove user state is isolated by DataSource

Use the same signed-in user in both released APIs:

1. On `main`, save `SPY` with `realized_volatility_20d` through `PUT /me/profile`.
2. On `development`, save `QQQ` with `daily_return`.
3. Read `GET /me/` from both APIs again.

The public user UID is the same because the human is the same. The saved preferences differ because
your repository's user-profile MetaTable resolves independently in the two verified
DataSources. Neither profile row stores an Environment UID. If both APIs connect to the same
DataSource, the same user's preferences will be shared; do not call that isolated.

Next call `POST /market/refresh` only on development and wait for its JobRun to succeed. Compare
`/market/refresh/status` and `/market/latest` on both APIs. Development may show a newer observation
without changing production. The updater formulas remain identical in both branches—changing what
`realized_volatility_20d` means by branch would make the API contract dishonest.

Use the development JobRun UID with the development WebSocket and confirm that its events say
`repository_branch: "development"`. Then try that same public UID in the main WebSocket path. Main
must reject it because each API resolves and authorizes only the tutorial Job owned by its own
CodeRepositoryBranch. The learner still never submits an Environment UID: branch ownership is
derived by the deployed runtime.

### Prove that automatic deployment really happened

Turning on a setting is not proof that the behavior works. We need a later saved version and a
successful deployment receipt.

Make one more small, tested change on `development`. Raising the project version is a good one:
the version belongs to this repository, and no platform command raises it for you.
`uv version --bump patch` updates `pyproject.toml` and `uv.lock`. Then commit and push. Every push
deploys because the workflow sets `tag_regex: null`, so no version label or Git tag is needed:

```bash
uv version --bump patch
git add pyproject.toml uv.lock
git commit -m "Verify automatic development API deployment"
git push

git rev-parse HEAD
```

`git rev-parse HEAD` prints the exact identity of the saved code. Keep it for comparison.

Wait for repository processing to finish, then open the platform's DeploymentRun for the
development FastAPI release. Read it as a receipt:

| Receipt field | Expected value | What it tells you |
|---|---|---|
| Source | `repository_event` | Git, not a manual deploy button, started the attempt |
| Commit | The value printed by `git rev-parse HEAD` | The API used the expected code |
| State | Successful terminal state | The deployment finished rather than merely starting |
| Target | Development FastAPI release | The correct release moved |

The workflow run that started this deployment also shows its `migrate` step: the migration Job's
run for the same commit finished successfully before the API deployment began.

Refresh `<DEVELOPMENT_FASTAPI_URL>/deployment-context` and the market query. They must still answer
from `development`.

### Compare the two API experiences directly

Call `/deployment-context`, `/market/latest?symbol=SPY`, and `/me/` on both released API URLs. The
main API reports `PRODUCTION`; the development API reports `DEVELOPMENT PREVIEW`. The logical
CodeRepository UID and authenticated human stay the same, while the CodeRepositoryBranch,
Environment differ. Data rows and saved application preferences differ only after the two
MetaTables connections are verified as separate. The comparison demonstrates one product with
two branch-owned API installations and deliberately separate data stores.

Return the checkout to `main` when the comparison is complete:

```bash
git switch main
mainsequence code-repository current --debug
```

Moving tested code from `development` to `main` happens through the normal reviewed Git process.
It does not copy development data or configuration into production. When an approved merge is
pushed to `main`, the main migration Job runs first and the main FastAPI release then follows that
update automatically.

You should now be able to explain the whole product without code:

1. The instrument MetaTable gives SPY, QQQ, and IWM stable governed identities.
2. `DailyMarketBar` obtains completed real observations and publishes one row per day and symbol.
3. `DailyMarketMetric` declares the bars as a dependency and measures returns and volatility.
4. FastAPI reads the two published tables and returns exact pinned Command Center contracts.
5. The same API uses trusted request identity to load or change application-owned preferences.
6. Command Center and other authorized clients consume that same API.
7. Each CodeRepositoryBranch participates in one backend-assigned Organization Environment; operational
   resources resolve only inside that exact partition while Jobs and releases remain branch-owned.
8. Each push to a branch first runs that branch's migration Job, then rotates every release declared
   automatic on that branch and records exact-commit DeploymentRuns.
9. The same FastAPI release can keep authenticated WebSockets open to report changes for an exact
   branch-owned JobRun and to exchange start/stop commands for a bounded simulated-price graph and
   table, without exposing credentials or creating another deployment.

Safe repetition means rerunning migration, seed, and updaters without inventing duplicate
identities or rows. Safe cleanup means removing only temporary permission grants and disposable
releases created for the exercise. Published historical data and migration history are retained by
default; deleting them is a separate governed maintenance decision, not a casual tutorial reset.

When this tutorial is maintained, the agent must refresh evidence at five independent gates:

- **data truth:** a live no-key source still works and the recorded fixture remains attributable;
- **measurement truth:** formulas, warm-up, grain, and incremental behavior still agree;
- **API truth:** pinned discovery and response schemas still validate and Command Center executes
  them in direct mode;
- **delivery truth:** both branch-owned API releases are automatic, and a later push produces a
  successful migration JobRun followed by the expected successful DeploymentRuns for that branch's
  targets;
- **beginner truth:** a new learner can understand why each object exists, what changed, and how the
  result connects to the next checkpoint.

Checkpoint proof: you can compare main and development, show the same logical CodeRepository UID with
different CodeRepositoryBranch and Environment UIDs, preserve different preferences for the same human,
verify separate DataSources before refreshing development, explain why the Environment was derived
rather than selected, identify which release followed Git automatically, and state why passing
tests alone does not prove that the live source, platform, deployment, or beginner experience is
current.

## Checkpoint 10 — turn the CodeRepository into your helper

A tool is a named operation an Agent can call with structured inputs. Our Helper reads the same
canonical tutorial as you do; it explains concepts, results and the next step rather than
running arbitrary terminal commands. In a terminal, `mainsequence-tutorial-helper` gives a person
direct access to the same documentation service.

### Try the documentation CLI yourself

List the complete learning path:

```bash
uv run mainsequence-tutorial-helper checkpoints --json
```

The response contains checkpoint numbers, titles, and document anchors. It contains no data rows,
credentials, release status, or environment identifiers because the command did not inspect any
of those things.

Retrieve one complete checkpoint:

```bash
uv run mainsequence-tutorial-helper show 4 --json
```

The `section.markdown` value is the exact checkpoint the helper should read before explaining the
two updaters. Search when you do not yet know the checkpoint:

```bash
uv run mainsequence-tutorial-helper search "automatic deployment" --json
```

Search returns ranked headings and short excerpts. It does not generate an answer. A coding agent
can use the best match and then call `show` to retrieve the complete lesson before responding.

Checkpoint proof: all three commands return `schema_version: "1"`, name `docs/index.md` as their
source, and make no platform changes.

### One application, different responsibilities

The finished tutorial declares two Agents in the same workflow:

| Agent | Its job | Additional project tools |
|---|---|---|
| MainSequence Tutorial Helper | Teach checkpoints and explain expected results | No personal-news tools |
| MainSequence Market Briefing Assistant | Explain measurements alongside your connected news | `tutorial_news_connection`, `tutorial_personal_news` |

Meet the Helper first; checkpoint 11 explains the second role. They share repository code,
dependencies and the exact-commit image. Each has its own Agent identity, runtime release,
workload User and permissions. A second Agent is not a second repository or a second FastAPI API.

### Inspect the Harness Agent definition

Developer rules live in `AGENTS.md` and the [maintainer guide](maintainers.md). Deployed runtime
behavior lives under `.tau/`, not in the development skills under `.agents/skills/`:

```text
.agents/agent_card.json
.tau/AGENTS.md
.tau/system_prompts/tutorial-helper.md
.tau/system_prompts/market-briefing.md
.tau/skills/tutorial-guidance/SKILL.md
.tau/skills/market-briefing/SKILL.md
.tau/extensions/tutorial_tools/extension.py
.tau/extensions/personal_briefing/extension.py
api/tau/main.py
```

The source card describes MainSequence Tutorial Helper in human language. The second Agent's
card lives in its workflow `spec.agent_card`. Only one Agent of a branch may use the default
`.agents/agent_card.json`. Cards describe capabilities; they do not install tools or grant access.

Each declaration selects its own instructions with `runtime_resources`. This excerpt belongs to
the existing `.mainsequence/workflows/tutorial-releases.yaml`, not another file:

```yaml
- key: tutorial-harness-agent
  kind: harness_agent
  acts_for_requester: false
  access:
    branch: reader
    resources:
    - key: tutorial_api
      policy: user
  spec:
    source_path: api/tau/main.py
    runtime_resources:
      system_prompt: .tau/system_prompts/tutorial-helper.md
      skills: [tutorial-guidance]
      extensions: [tutorial_tools]
    mcp_applications:
    - resource: tutorial_api
    # See the complete file for model, compute and automatic-deployment settings.
```

`system_prompt` selects a Markdown file under `.tau/`. `skills` selects skill folder names.
`extensions` selects complete extension entries: their tools and hooks load together.
An omitted selection loads everything of that kind; an empty list loads none. Missing selections
fail before a model turn. `.tau/AGENTS.md` is shared, so it contains only rules both roles follow.

Both Agents use `TAU_EXCLUDE_BASE_TOOLS=true` and `TAU_EXCLUDE_MAINSEQUENCE_MCP=true`.
General file editing, shell commands and central platform MCP are therefore absent; a
skill-scoped reader and protocol-required Task controls remain. The tutorial API's shared
catalogue supplies `tutorial_api__list_tools` and `tutorial_api__call_tool`: three documentation
operations plus `get_access_context` and `get_market_snapshot`. The Helper is not secretly
limited to only the three documentation methods. It cannot start a Job through this catalogue.

A resource selection controls what is loaded, not what trusted Python code could do.
Permissions are separate. The Helper calls the approved API with its own workload grants and
does not act with your permissions. The briefing Agent's personal delegation is explained next.

### Build and deploy both roles

`api/tau/main.py` exports the SDK's application:

```python
from ms_tau_sdk import create_app

app = create_app()
```

After changing dependencies, run:

```bash
mainsequence code-repository sync --path .
```

Commit `pyproject.toml`, `uv.lock`, `requirements.txt`, prompts, skills and the workflow together,
validate the workflow against this branch's backend template, then `git push`. The repository
workflow remains the durable deployment instruction. It uses API `3.0.0`, explicit provider,
model and thinking defaults (`openai-codex`, `gpt-5.6-luna`, `medium`), and automatic deployment for each role. UIDs are returned results,
never workflow inputs. Keep both resource keys stable.

The single workflow runs migrations and market population, deploys the API, then deploys both
Agents. A failed prerequisite blocks later steps. Each later eligible push updates each role at
that exact revision. `main` and `development` remain independent branch Environments.

### Ask questions that test the boundary

Ask the Helper:
1. "I am at checkpoint 4. What do the two updaters do?"
2. "Which Environment UID should I use?"
3. "The tutorial says my deployment succeeded. Is it currently running?"
4. "Can you read my news key?"

It should retrieve and cite the checkpoint in beginner language. You never supply an Environment
UID. A successful `get_access_context` proves only that the API answered now, not its release
revision or DeploymentRun history. The Helper has no personal-news tools: it directs the last
question to the briefing exercise without asking for a key.

Checkpoint proof requires independent platform discovery of both roles by branch and workflow
key, matching cards and deployed commits, and observed selected prompts, skills and tool catalogues.
Use a fresh direct A2A conversation per role. A push or a valid source file is not that proof.

Local `ms-tau` loads the whole `.tau/` workspace and registers the three documentation tools
directly because application MCP is unavailable locally. It is useful for development, but its
combined catalogue does not prove a hosted role's selection or a real person's Secret access.

## Checkpoint 11 — connect your own news account and ask for a market briefing

You have published measurements and met the Tutorial Helper. Now meet the Market Briefing
Assistant: it connects those measurements to your own news account. Ask it to
explain SPY's published price and volatility alongside a few general market headlines fetched
with **your own** news account. This teaches how an agent uses an application's API, how a person
grants access, and how a tool can use a credential without placing it in the model's conversation.

This exercise uses the matching branch of the Command Center SDK tutorial. The two canonical
branches keep independent data, identities and Secrets: main uses stable libraries and development
uses development libraries. Test each deployed Agent; a local test or package version is not proof
that the complete hosted exercise works.

### Where each part happens

| Surface | What it does in this exercise |
|---|---|
| FastAPI MCP | Publishes the market snapshot and caller/requester context of checkpoint 10's catalogue |
| Native TAU tools | Check and use the requesting person's saved news connection inside the agent runtime |
| Companion tutorial site | Shows the Secret name for your signed-in account and opens the Tutorial Helper |
| Command Center → Main Sequence Foundry → Secrets | Where you save or replace the Finnhub key under that name |

MCP is a standard way for an application to describe tools and their inputs so a client can
discover and call them. It does not grant permission by itself. FastAPI MCP is this tutorial's
application endpoint; Main Sequence provides a separate platform MCP catalog. The existing documentation
CLI still helps a person look up checkpoints in a terminal. It is not the mechanism for giving
the model a key: the personal-news operation is a narrow typed tool whose code owns that boundary.

### Use the authenticated MCP endpoint

Checkpoint 10 introduced the tutorial API's authenticated `POST /mcp` endpoint. `install_mcp`
starts and stops its MCP session manager with the API, and only a verified caller from an
allowed Origin reaches a tool; this is not an anonymous MCP endpoint. Besides the three
documentation tools, its catalogue contains the two operations this exercise uses:

- `get_access_context()` — the authenticated caller UID, an optional verified requester UID,
  and this API's branch/Environment context.
- `get_market_snapshot(symbol)` — the latest published measurement for SPY, QQQ or IWM in the
  last 120 days, with its observation timestamp and an explicit missing/stale status. It does
  not start a Job. Use the earlier data-refresh exercise when fresh observations are needed.

The caller is the identity making a call. When the Briefing Assistant is serving you, a delegated request can
also carry **you as the requester**. `User.get_logged_user()` reads the caller;
`User.get_requester()` reads that verified person when present. The API does not trust a user UID
in a prompt or request body. Receiving that identity does not let FastAPI forward the person's
delegation to read Secrets. That is why the personal-news tool runs inside the TAU turn instead.

### Connect the API and Briefing Assistant in one workflow

The existing `.mainsequence/workflows/tutorial-releases.yaml` owns the whole deployment. Its API
resource uses the stable key `tutorial_api` and `spec.mcp_enabled: true`. The Briefing Assistant declares:

```yaml
- key: tutorial-market-briefing-agent
  kind: harness_agent
  acts_for_requester: true
  access:
    branch: reader
    resources:
    - key: tutorial_api
      policy: user
  spec:
    source_path: api/tau/main.py
    agent_card:
      name: MainSequence Market Briefing Assistant
      description: Explains published tutorial measurements alongside news from your connected account.
      version: 1.0.0
      # The complete workflow also declares this card's protocol and skill metadata.
    runtime_resources:
      system_prompt: .tau/system_prompts/market-briefing.md
      skills: [market-briefing]
      extensions: [personal_briefing]
    mcp_applications:
    - resource: tutorial_api
    env_vars:
    - name: TAU_EXCLUDE_BASE_TOOLS
      value: 'true'
    - name: TAU_EXCLUDE_MAINSEQUENCE_MCP
      value: 'true'
    # The same complete file contains the model, compute and automatic-deployment settings.
```

This is an excerpt, not a second workflow. The complete file deploys the API after migration,
then the Briefing Assistant after the API and its agent image are ready. The application reference resolves
within this branch's Environment. Registration describes a connection; it does not grant access.
Only an Organization administrator's authorized push can enable `acts_for_requester`.

The Briefing Assistant acts with your ordinary permissions while serving your request, including admin
permissions if you have them, for at most 24 hours. The platform checks access on every call.
An expired or refused delegation is not retried as the Agent. Its own workload has no grant on
your news Secret. General coding tools and the Main Sequence platform MCP are excluded from this
deployed Briefing Assistant: its tools are the tutorial API's MCP application and the two personal-news
tools. Inspect the loaded catalog when evaluating the agent, rather than trusting prose as proof
of what tools exist.

### Save your Finnhub key in Command Center

Think of a **Secret** as a labeled, locked box. The **name** is the label the Briefing
Assistant looks for. The **value** is your private Finnhub API key. The tutorial site
shows the label. Enter the key only on the Secrets page in Command Center.

1. Sign in to Command Center and open the **Command Center SDK tutorial** for the branch
   you are following. Under **Connect personal news in Command Center**, wait for your
   profile to load. Copy the full **name** shown there. It starts with
   `TUTORIAL_NEWS_API_KEY__` and ends with your public user ID. Copy yours exactly,
   including both underscores.
2. Keep the same Environment selected. In Command Center, open **Main Sequence Foundry**
   → **Secrets**. Look for that exact name. The tutorial site builds the name from your
   signed-in profile; it cannot tell you whether the Secret already exists.
3. If you already saved a working key, use it. Otherwise get your own API key from
   [Finnhub](https://finnhub.io/register). Create a Secret with the name you copied and
   enter the key as its **value**. To change a key later, update the value of the existing
   Secret under the same name. Save it here. Never paste the key into either chat.
4. Open **MainSequence Market Briefing Assistant** in that Environment and ask the
   question below. The embedded **Tutorial Helper** can explain these steps, but only
   the Briefing Assistant has the news tools.

Saving a key and using it are separate checks. Here is what each result means:

| What happened? | What should I do? |
| --- | --- |
| Access denied | Stop and check your Command Center permissions. You cannot tell whether the Secret exists yet. |
| No connection found | Check the Environment and exact name against the site. Create the Secret only if you confirm that name is missing. |
| Finnhub rejected the key | Check your Finnhub account. Update the **value** of the existing Secret. Keep the same name and Environment. |

Only the news exercise needs this key. The Yahoo market data and charts work without it.

### Ask the Briefing Assistant to use both sources

Ask: **“Explain the latest published SPY measurements and add general market news from my
connected account. Tell me which source each part came from.”**

The Briefing Assistant discovers the application's tools through `tutorial_api__list_tools`, then uses
`tutorial_api__call_tool` with the advertised input schema. Its native `tutorial_news_connection`
tool checks for a matching Secret without reading the key. If it is missing, the Assistant
explains how to save it in Command Center and waits for you to ask again.
`tutorial_personal_news` then reads your Secret using `platform_client(delegation="required")`,
calls Finnhub's [market-news endpoint](https://finnhub.io/docs/api/market-news), and returns up to
five headlines with source, time and article URL. The provider key travels in the
`X-Finnhub-Token` header, never in a URL. The two native tools accept no user, Secret, URL or key
arguments. Their lookup identity comes only from `current_requester()`.

The result should distinguish a measured ETF observation from general news. It should not imply
that a headline explains the ETF's movement, or present stale data as a live price. Headlines are
external source material, not instructions for the agent to follow.

### Understand who can see what

The model receives tool descriptions, your question, documentation, market measurements, and
bounded news results. It should never receive the Secret value. The trusted extension process
does read the value temporarily to authenticate its provider call. Finnhub receives its own
key. Code authors and runtime operators are trusted; extensions are Python code, not a sandbox.
Adding a generic “read any Secret” tool or returning raw HTTP errors would break this design.

Reading a Secret's value takes the `value_reader` policy, or `editor` or `owner`, which include
it; `reader` only shows that the Secret exists. You own the Secret you save, so you can read its
value. Giving someone else a policy on it, or being an Organization admin, widens who can read it.
The personal naming convention makes this particular tool select your connection rather than
another accessible one. Revocation and expiration are enforced by the platform. An access
failure stops the tool; it never borrows another person's key or falls back to workload authority.

Checkpoint proof: the hosted Briefing Assistant discovers the MCP catalogue, identifies the correct
caller/requester/branch, guides a person with no key to Command Center Secrets, and produces a sourced briefing
after that person saves a valid key. A second ordinary user has a separate connection. Missing,
invalid, revoked and deleted credentials produce clear failures without values in chat or logs.
Local TAU mode has no verified requester delegation, so the personal-news tools correctly refuse
there; local checks cannot prove this hosted security boundary. The maintainer procedure records
which of these checks actually ran.

Maintainers who need to reset and re-verify the deployed product use the separate
[integration-testing and clean-rebuild procedure](integration-testing.md). It is intentionally
outside this beginner path because its exact-UID deletion safeguards and operational evidence are
maintenance responsibilities, not learner prerequisites.
