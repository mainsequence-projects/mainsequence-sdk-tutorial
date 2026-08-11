# Build and operate one daily-price product with MainSequence

This is one tutorial with one continuous outcome. You do not need to be a
software developer, know SQL, understand containers, or know how Main Sequence
is implemented.

By the end, two sample assets have deterministic daily prices. You will run the
process that publishes those prices, inspect them, share them deliberately, and
read the same published table through an API and a dashboard. You will then
freeze the Project as an image, run it as a Job, and learn what each platform
object means.

Complete every checkpoint in order. Each checkpoint begins from the state
created by the previous one.

## Before you begin

You need:

- the supported `mainsequence` CLI and `uv`;
- a Main Sequence account with edit permission on the tutorial Project;
- access to a non-production Main Sequence environment;
- the local Project checkout created by `mainsequence project set-up-locally`;
- for checkpoint 5 only, a test user ID supplied by the tutorial maintainer.

Run commands from the Project root. The folder name may include the Project UID;
that is normal.

Never display, paste, or commit `.env`. The setup command creates that file so
the SDK knows which backend and Project this checkout belongs to.

## Checkpoint 0 — understand the product before running it

The product has one producer and three consumers:

- `Asset` is a stable table containing
  `TUTORIAL_ASSET_A` and `TUTORIAL_ASSET_B`.
- `DailyPrice` is a DataNode. It is the repeatable process that publishes four
  price rows.
- `scripts/inspect_prices.py`, FastAPI, and Streamlit are consumers. They read
  the published table; they do not calculate prices again.

The platform concepts have different jobs:

- A **Project** connects source code, environment configuration, data, images,
  Jobs, and releases.
- A **MetaTable** is the governed catalog identity for a table. It describes
  what the table contains, where it lives, and who can use it.
- A **migration** creates or changes the physical database structure and
  finalizes the matching MetaTable catalog records.
- A **DataNode** is a repeatable update process. Its update identity is separate
  from the table it writes.
- An **image** freezes one pushed Git commit and its dependencies.
- A **Job** says what entrypoint to run and on which image. A **JobRun** is one
  observable attempt.
- A **project resource** is a discovered API or dashboard in a Git revision. A
  **release** runs that resource from a matching image.

All files share identities from
`src/mainsequence_sdk_tutorial/contracts.py`. The two most important are:

```text
mainsequence_sdk_tutorial__asset
mainsequence_sdk_tutorial__daily_price
```

Checkpoint proof: you can explain that a DataNode produces data, while the
script, API, and dashboard consume the already-published table.

## Checkpoint 1 — confirm the canonical Project

Confirm your account:

```bash
mainsequence user
```

Confirm the current Project from this checkout:

```bash
mainsequence project current
```

The expected Project is:

```text
name: mainsequence-sdk-tutorial
uid: 6ef49578-7630-45a9-b968-5f00fb8f1ff9
repository: mainsequence-projects/mainsequence-sdk-tutorial
branch: main
```

Confirm the local Git relationship without changing it:

```bash
git status --short --branch
git remote get-url origin
```

If `mainsequence user` reports that you are not logged in, stop and use the
supported login flow for your non-production backend. Do not work around
authentication by copying a token into source code.

Checkpoint proof: the CLI identifies the expected Project and Git reports the
expected remote branch. Record any existing local changes before continuing;
never discard changes you do not own.

## Checkpoint 2 — inspect the supplied product

Install exactly the dependencies declared by this Project and run its offline
checks:

```bash
uv sync
uv run pytest
uv run ruff check .
```

If the CLI reports a newer GitHub release but `uv` keeps an older package
version in `uv.lock`, refresh only the SDK's registry metadata and synchronize
again:

```bash
uv lock --upgrade-package mainsequence --refresh-package mainsequence
uv sync
```

This is a cache-recovery step, not a reason to add a workstation-local SDK path.

Then inspect the complete product tree:

```bash
find src scripts dashboards tests docs -type f -not -path '*/__pycache__/*' | sort
```

The important files are:

| File | Purpose |
|---|---|
| `src/mainsequence_sdk_tutorial/contracts.py` | one source for Project, table, Job, API, and dashboard identities |
| `src/mainsequence_sdk_tutorial/models.py` | Asset and DailyPrice SQLAlchemy/MetaTable contracts |
| `src/mainsequence_sdk_tutorial/migrations/` | supplied migration provider and first revision |
| `src/mainsequence_sdk_tutorial/daily_price.py` | deterministic DataNode |
| `src/mainsequence_sdk_tutorial/consumers.py` | shared read path used by all consumers |
| `scripts/seed_assets.py` | idempotent Asset fixture |
| `scripts/daily_price_launcher.py` | local and Job entrypoint |
| `scripts/inspect_prices.py` | terminal consumer |
| `api/tutorial_api/main.py` | FastAPI consumer and discoverable release entrypoint |
| `dashboards/tutorial_price_dashboard/app.py` | Streamlit consumer |

The two assets and four price observations are deliberately fixed. A repeat run
can therefore prove idempotency instead of generating confusing new values.

Checkpoint proof: every file in the table exists, the tests pass, and the
canonical identity tests show that models and consumers agree.

## Checkpoint 3 — create and seed the Asset MetaTable

The model describes the contract, but declaring a Python class does not create a
database table. The migration provider coordinates three things:

1. reserve or reuse the governed MetaTable identities;
2. let Alembic create the physical schema;
3. finalize those MetaTables as active catalog resources.

Ask Alembic for the current revision, apply the supplied revision, then ask
again:

```bash
uv run --env-file .env mainsequence migrations current \
  --provider mainsequence_sdk_tutorial.migrations:migration

uv run --env-file .env mainsequence migrations upgrade \
  --provider mainsequence_sdk_tutorial.migrations:migration \
  head

uv run --env-file .env mainsequence migrations current \
  --provider mainsequence_sdk_tutorial.migrations:migration
```

Seed the two Asset rows:

```bash
uv run --env-file .env python scripts/seed_assets.py
```

Run the same seed command again. It should update or reuse the same two rows,
not create duplicates.

List the catalog and find
`mainsequence_sdk_tutorial__asset`:

```bash
uv run --env-file .env mainsequence meta-table list \
  --filter identifier=mainsequence_sdk_tutorial__asset
```

Use the returned UID to inspect its contract:

```bash
uv run --env-file .env mainsequence meta-table detail <ASSET_META_TABLE_UID>
```

If migration reports that the Project UID is missing, confirm you are in the
Project root and that `.env` exists. Do not print the file.

Checkpoint proof: the migration is at revision `0001`, the Asset identifier
resolves to one active MetaTable, and the seed returns exactly the two canonical
asset identifiers on both runs.

## Checkpoint 4 — publish DailyPrice and prove a safe rerun

Run the canonical launcher:

```bash
uv run --env-file .env python scripts/daily_price_launcher.py
```

The DataNode uses the registered storage contract
`mainsequence_sdk_tutorial__daily_price`. Its first useful update publishes:

| UTC day | Asset | Close |
|---|---|---:|
| 2026-01-05 | TUTORIAL_ASSET_A | 100.0 |
| 2026-01-05 | TUTORIAL_ASSET_B | 200.0 |
| 2026-01-06 | TUTORIAL_ASSET_A | 101.5 |
| 2026-01-06 | TUTORIAL_ASSET_B | 198.5 |

Run the launcher a second time:

```bash
uv run --env-file .env python scripts/daily_price_launcher.py
```

The second run may still create observable update lifecycle information, but
the updater returns no new rows because the latest stored day is already
2026-01-06. The table must still contain four rows, not eight.

Checkpoint proof: the daily-price identifier resolves, the four expected rows
exist, the run has a stable update identity, and the second run adds no duplicate
price grain.

## Checkpoint 5 — inspect and share the published table

Read the table through `APIDataNode`:

```bash
uv run --env-file .env python scripts/inspect_prices.py
```

This is a consumer path. It resolves the logical identifier and lets the backend
provide the physical table and data-source details. The script never duplicates
a physical table name.

Inspect current viewers:

```bash
uv run --env-file .env mainsequence meta-table can_view \
  <DAILY_PRICE_META_TABLE_UID>
```

For the permission exercise, ask the maintainer for a non-production test user
ID. Grant view access, confirm it, and then remove only the access you added:

```bash
uv run --env-file .env mainsequence meta-table add_to_view \
  <DAILY_PRICE_META_TABLE_UID> <TEST_USER_ID_FROM_MAINTAINER>

uv run --env-file .env mainsequence meta-table can_view \
  <DAILY_PRICE_META_TABLE_UID>

uv run --env-file .env mainsequence meta-table remove_from_view \
  <DAILY_PRICE_META_TABLE_UID> <TEST_USER_ID_FROM_MAINTAINER>
```

Do not guess a user ID and do not remove permissions you did not add.

Checkpoint proof: the script prints the expected four rows, the logical
identifier is visible, and the temporary permission appears and is removed.

## Checkpoint 6 — expose the same data through FastAPI

Start the local API:

```bash
uv run --env-file .env uvicorn api.tutorial_api.main:app \
  --host 127.0.0.1 \
  --port 8001
```

In another terminal:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/prices
```

`/health` proves the local application is running. `/prices` uses the same
`APIDataNode` read path as the terminal script. A request reaching a local
FastAPI function is not automatically authorized to backend data; the SDK still
needs the Project/session context loaded from `.env`.

Stop the local server with Ctrl-C.

Checkpoint proof: `/health` returns `status: ok` and
`/prices` returns the same four rows and canonical daily-price identifier.

## Checkpoint 7 — visualize the same data in Streamlit

Start the supplied dashboard:

```bash
uv run --env-file .env streamlit run \
  dashboards/tutorial_price_dashboard/app.py
```

Open the local URL printed by Streamlit. You should see:

- one line for each asset;
- two UTC days;
- the same four rows below the chart.

The chart is not another producer. It calls the same shared consumer function,
which resolves `mainsequence_sdk_tutorial__daily_price`.

Stop Streamlit with Ctrl-C.

Checkpoint proof: the chart and table show both assets, both dates, and the same
prices observed in checkpoints 4–6.

## Checkpoint 8 — prepare one versioned Project revision

An image can only be built from a commit already pushed to the Project remote.
First inspect exactly what would enter that revision:

```bash
git status --short
git diff --check
uv run --env-file .env mainsequence project sync \
  --path . \
  --message "Complete the daily-price tutorial product" \
  --dry-run
```

Read the dry-run output. It will plan a package-version update, lock and sync
dependencies, export `requirements.txt`, commit, create a backend-owned tag,
and push the branch and tag.

Only when the listed changes belong to this tutorial, execute the same command
without `--dry-run`:

```bash
uv run --env-file .env mainsequence project sync \
  --path . \
  --message "Complete the daily-price tutorial product"
```

This command changes Git and the shared provider repository. Never include
unrelated local files.

Checkpoint proof: the working tree is clean, the pushed commit contains only
the tutorial revision, and its annotated Project tag exists on the remote.

## Checkpoint 9 — schedule the producer and release the consumers

Create a Project image from the pushed commit:

```bash
uv run --env-file .env mainsequence project images create --path .
```

Record the ready `<IMAGE_UID>` and its Git commit. They must match checkpoint
8.

Create one daily scheduled Job:

```bash
uv run --env-file .env mainsequence project jobs create \
  --name "MainSequence SDK Tutorial - Daily Price Update" \
  --execution-path scripts/daily_price_launcher.py \
  --related-image-uid <IMAGE_UID> \
  --schedule-type interval \
  --schedule-every 1 \
  --schedule-period days \
  --schedule-recurring
```

Record `<JOB_UID>`, trigger it once, list its runs, and inspect the terminal
run's logs:

```bash
uv run --env-file .env mainsequence project jobs run <JOB_UID>
uv run --env-file .env mainsequence project jobs runs list <JOB_UID>
uv run --env-file .env mainsequence project jobs runs logs <JOB_RUN_UID> \
  --poll-interval 10 \
  --max-wait-seconds 900
```

The expected terminal state is `SUCCEEDED`. A failed JobRun is evidence, not a
reason to create a duplicate Job. Read its sanitized logs and classify the
failure before retrying.

List resources discovered for the pushed commit:

Main Sequence discovers deployable consumers by their Project paths. FastAPI
must use `api/<name>/main.py`; Streamlit must use
`dashboards/<name>/app.py`, with a `README.md` in the same dashboard directory.
These are platform discovery contracts, not arbitrary folder suggestions.

```bash
uv run --env-file .env mainsequence project project_resource list --path .
```

Create one release for the FastAPI resource and one for the dashboard. Select
resources whose commit matches the image:

```bash
uv run --env-file .env mainsequence project project_resource create_fastapi \
  --path . \
  --related-image-uid <IMAGE_UID>

uv run --env-file .env mainsequence project project_resource create_dashboard \
  --path . \
  --related-image-uid <IMAGE_UID>
```

Checkpoint proof: the image and resources point to the same pushed commit, one
JobRun succeeds, and both releases become reachable and return/render the same
published DailyPrice rows.

## Checkpoint 10 — explain, repeat, and clean up safely

Reconstruct the full product:

```text
Project
  -> migration provider
      -> Asset MetaTable
      -> DailyPrice storage MetaTable
  -> DailyPrice DataNode
      -> image
          -> scheduled Job
              -> JobRun
  -> APIDataNode read path
      -> terminal script
      -> FastAPI project resource -> release
      -> Streamlit project resource -> release
```

Now verify these repeat guarantees:

- applying the migration again leaves revision `0001` current;
- seeding assets again keeps exactly two Asset rows;
- running DailyPrice again adds no duplicate price rows;
- local API and dashboard consumers still agree;
- a failed JobRun remains observable and does not require a duplicate Job;
- releases remain tied to the image's immutable Git commit.

Cleanup is deliberately narrow:

- remove only the temporary permission created in checkpoint 5;
- stop local FastAPI and Streamlit processes;
- retain the tutorial MetaTables, image, Job, JobRuns, and release evidence
  unless the maintainer explicitly authorizes deleting exact UIDs;
- never delete the canonical Project or repository as tutorial cleanup.

You have completed the tutorial when you can explain, in plain language, the
difference between code in a Project, a governed table, the process that updates
it, one frozen runtime image, a Job definition, one JobRun attempt, a discovered
consumer resource, and a deployed release.
