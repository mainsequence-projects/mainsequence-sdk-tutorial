# MainSequence SDK tutorial design contract

## Status

**Implemented in the canonical tutorial Project; every maintenance run must
re-verify the design and execution gates.**

This document defines what the one complete `mainsequence-sdk-tutorial` learning
experience must teach and how its concepts correspond to the Main Sequence
backend, SDK, and workload runtime. Implementation does not imply that a current
run passes; Gates A, B, and C require fresh evidence.

### Design baseline

This concrete design was derived from a complete review of the canonical tutorial
and targeted source verification on 2026-08-09 against:

- `mainsequence-sdk` branch `main`, commit
  `32512715dc082bec778ee4c491e3e90ba67ef1d6`, package version `6.0.7`;
- `tdag-django` branch `development`, commit
  `47a7ce5e3520553caa4411f3d1a1fd16cdf0d869`.

Those revisions are evaluation provenance, not permanent compatibility pins. A
maintenance run must record and verify the revisions it actually uses. Neither
repository's remote freshness was established during the design review.

## Purpose

The tutorial is a single, coherent learning experience for a beginner. Its job
is not only to demonstrate commands that happen to run. It must also teach an
accurate mental model of the Main Sequence concepts that the learner is using.

The tutorial therefore has two independent technical obligations:

1. **Execution correctness:** the complete flow runs successfully from the
   documented clean starting state.
2. **Backend and concept alignment:** the concepts, names, SDK behavior, and
   backend behavior presented by the tutorial agree with the current supported
   contracts.

Beginner comprehension is a cross-cutting quality requirement for both
obligations. A tutorial is not complete when it runs but teaches the wrong model,
or when it explains the right model but does not run.

## Relationship to the maintenance workflow

This is the tutorial-content design contract. The separate tutorial maintenance
workflow in the
[Main Sequence maintenance catalog](https://github.com/Main-Sequence-Server-Side/MaintenaceLoops/blob/main/docs/mainsequence-sdk-tutorial-maintenance.md)
is the operational procedure that reads, evaluates, executes, updates, verifies,
and escalates defects in the tutorial.

The maintenance workflow must load this design specification before evaluating
the tutorial. Changes to the intended learning path or concept inventory belong
here; run state, evidence, blockers, and issue links belong in the maintenance
run folder.

## Tutorial identity and ownership

- The canonical tutorial documentation belongs to this
  `mainsequence-sdk-tutorial` repository.
- The runnable flow uses the real Main Sequence Project named
  `mainsequence-sdk-tutorial`.
- The Project is the learner-facing source of tutorial files, configuration,
  fixtures, dependencies, entrypoints, and repeatable examples.
- The maintenance agent's `.work/` folder is not part of the tutorial and must
  never be a hidden prerequisite.
- The tutorial consumes the public `tdag-django` API through the SDK. The
  [API–SDK contract](https://github.com/Main-Sequence-Server-Side/MaintenaceLoops/blob/main/cross-project/api-sdk-alignment/contract.md)
  is the authoritative interaction contract; this document does not replace it.

## Learning contract

### Audience

The intended learner:

- is new to Main Sequence concepts;
- is not an experienced software developer;
- does not know the internal backend architecture;
- cannot infer omitted setup, permissions, or intermediate actions;
- needs to understand why an operation matters before learning how to perform it.

### Promised outcome

The tutorial must make this promise in beginner language:

> Using the real `mainsequence-sdk-tutorial` Project, you will publish a small,
> deterministic daily-price data product. You will create its table contract,
> run the process that updates it, inspect and share its output, schedule one
> update, and consume the same published dataset through a small API and
> dashboard. At the end, you will understand how the Project, MetaTable,
> DataNode, Job, image, API, dashboard, permission, and release fit together.

Every required section must contribute directly to that outcome. A capability
that does not help the learner build, inspect, share, schedule, consume, or
understand this one data product does not belong in the required path.

### Starting state

The learner is assumed to know how to open a terminal, copy a command, navigate
to a folder, and read a short Python example. The learner is not assumed to know
Git workflows, database migrations, HTTP, deployment infrastructure, or Main
Sequence terminology.

Before the required path starts, the tutorial must establish and verify:

- an explicitly authorized non-production Main Sequence environment;
- an authenticated account that can get or create the tutorial Project, use its
  configured data source, run tutorial workloads, and create tutorial releases;
- the current supported `mainsequence` CLI and its required local software;
- the exact Project named `mainsequence-sdk-tutorial`, resolved by exact name and
  verified by public UID, organization/owner, environment, and purpose;
- a dedicated local checkout mapped to that Project and opened in the supported
  project environment;
- a clean or explicitly understood repository state, with the current branch,
  commit, SDK version, and backend target recorded;
- one environment-provided test user or team for the permission checkpoint; no
  numeric user ID may be hard-coded in the tutorial.

If the Project exists, the tutorial reuses it only after verifying its identity.
If it does not exist, the tutorial creates it through the current supported SDK
or CLI workflow. Ambiguous ownership, an unauthorized environment, an unknown
dirty state, or a missing required permission blocks the tutorial.

The Project must supply every implementation file used later, including the
migration provider and revision, model definitions, deterministic fixture,
DataNode and launcher, API, dashboard, job entrypoint, dependency declarations,
tests, and checkpoint instructions. The learner may inspect and make a small
guided change, but must not be asked to invent a required module from a prose
description or copy it from another repository.

### Ending state

At the end, the authorized tutorial environment must contain one coherent set of
resources produced from the same Project and source revision:

- the canonical asset table and deterministic tutorial rows;
- the published daily-price MetaTable and at least one successful DataNode
  update;
- the intended read permission for the selected test user or team;
- one API endpoint and one dashboard that read that same published table;
- one Job associated with a matching project image and one inspected successful
  JobRun;
- the API/dashboard release evidence required by the supported deployment flow.

The learner must be able to describe in plain language:

- the daily-price data product they built and operated;
- which Main Sequence concepts were involved;
- what the SDK did on their behalf;
- what result was produced and where to find it;
- how to repeat the flow safely;
- which operations changed backend or Git state;
- how to remove temporary permission grants and reset or reuse the tutorial
  safely;
- what the next supported learning step is outside the tutorial.

### Scope boundaries

The required path covers only:

- Project discovery or creation and local setup;
- authentication and the minimum permissions needed for the path;
- one migration provider and one migration application;
- one static `Asset` MetaTable with deterministic tutorial rows;
- one time-indexed `DailyPrice` DataNode and its published storage;
- inspecting the update and querying the published table;
- one safe, reversible read-permission example;
- one FastAPI consumer and one Streamlit consumer of the same table;
- project sync, image, Job, JobRun, project-resource, and release concepts needed
  to schedule and deploy the example;
- repeat-run behavior, troubleshooting, and cleanup.

The following are explicitly outside the required tutorial:

- hand-written alternatives to the generated migration provider;
- reserve/finalize payload internals and raw backend requests;
- advanced Alembic revision theory or multi-provider migration design;
- higher-dimensional DataNode identity beyond the canonical
  `(time_index, asset_identifier)` grain, dependency graphs, and hashing
  internals;
- arbitrary SQL beyond the small governed operations used by this example;
- Artifacts, buckets, spreadsheet ingestion, external market-data providers, and
  private or production data;
- creating or revealing secrets on a command line;
- converting the Project into an agent, agent runtimes, Agent Cards, skills,
  MCP, and A2A;
- production deployment, destructive cleanup, and unsupported legacy commands;
- VS Code-specific or workstation-specific setup paths.

These capabilities may be linked as Knowledge or Reference material after the
learner completes the one tutorial. They must not appear as optional branches or
additional tutorials inside the required path.

## Canonical example and identity contract

The complete tutorial uses one example domain: two deterministic sample assets
and their generated daily closing prices. It must not switch to accounts,
customers, fixed-income instruments, random-number tables, vendor spreadsheets,
or another unrelated example in later sections.

The following identities are stable design inputs and must be declared once in
the tutorial Project. Documentation and consumers must import, read, or copy them
from that canonical source rather than independently reconstructing them.

| Identity | Stable value or rule |
|---|---|
| Main Sequence Project | Exact name `mainsequence-sdk-tutorial`; UID and environment are resolved, never guessed |
| Python package | `mainsequence_sdk_tutorial` |
| Canonical identity source | `src/mainsequence_sdk_tutorial/contracts.py` |
| Logical namespace | `mainsequence-sdk-tutorial` |
| Asset MetaTable identifier | `mainsequence_sdk_tutorial__asset`, derived once with `schema_table_name(PROJECT_TABLE_APP, "asset")` |
| Daily-price storage identifier | `mainsequence_sdk_tutorial__daily_price`, derived once with `schema_table_name(PROJECT_TABLE_APP, "daily_price")` |
| Migration provider | `mainsequence_sdk_tutorial.migrations:migration` |
| Sample assets | Synthetic identifiers `TUTORIAL_ASSET_A` and `TUTORIAL_ASSET_B`; no external market data |
| Job name | `MainSequence SDK Tutorial - Daily Price Update` |
| Job entrypoint | `scripts/daily_price_launcher.py` |
| API entrypoint | `src/apis/tutorial_api/main.py` |
| API routes | `/health` and `/prices`; `/prices` reads the canonical daily-price identifier |
| Dashboard entrypoint | `dashboards/tutorial_price_dashboard/app.py`; it reads the same daily-price identifier |
| Alembic-managed catalog and physical table identity | The supported migration contract uses the stable SQLAlchemy table name for both; derive it once and never manually duplicate it in consumers |
| Permission subject | Explicitly selected test user or team from the authorized environment; never a hard-coded database ID |

Changing one of these values is a tutorial-design change. The Project, tutorial
text, tests, API, dashboard, Job, and traceability evidence must be updated
together.

## Conceptual model the tutorial must communicate

Every important operation should be understandable at four levels:

1. **Learner goal:** what the learner is trying to accomplish and why it matters.
2. **Main Sequence concept:** the platform object, lifecycle, permission, or
   relationship involved.
3. **SDK representation:** the Python model, method, serialization, exception,
   or CLI behavior the learner uses.
4. **Observable result:** the output, state change, artifact, or error that proves
   what happened.

The tutorial should make the mapping between these levels visible instead of
presenting the SDK as unexplained magic.

## Backend–SDK alignment contract

The `tdag-django` ↔ `mainsequence-sdk` contract requires bidirectional checks.
The design review must therefore verify both directions:

- every backend capability intentionally taught by the tutorial has a supported
  and correctly explained SDK representation; and
- every SDK operation used by the tutorial resolves to a current backend route,
  schema, permission model, and behavior, unless it is explicitly a local SDK
  capability.

The review must cover the applicable contract surfaces:

| Contract surface | Tutorial design question |
|---|---|
| Route and HTTP method | What backend operation is represented, if any? |
| Path and query parameters | Are required inputs and defaults explained? |
| Request body | Does the example create the payload the backend accepts? |
| Response body and pagination | Can the learner interpret the returned object or page? |
| Authentication and authorization | Are credentials, permissions, and failure modes explained safely? |
| Errors and status codes | Does the tutorial explain expected failures and recovery? |
| Enums and discriminators | Are public values defined before use and kept current? |
| Nullability and cardinality | Does the explanation match what can be absent, singular, or repeated? |
| Defaults and deprecations | Are implicit behavior and migration warnings visible? |
| Async or long-running behavior | Are polling, retries, timeouts, and completion states explained when applicable? |

An item may be intentionally unsupported or out of scope, but that decision must
be recorded rather than silently omitted.

## Concept inventory and traceability matrix

The maintenance run must create or refresh a traceability matrix for the entire
tutorial. The following matrix defines the required conceptual coverage and the
current source authorities. Implementation status does not substitute for
current execution evidence.

| Required capability | Learner-facing meaning | Backend authority to verify | SDK authority to verify | Required tutorial checkpoint | Required evidence | Design status |
|---|---|---|---|---|---|---|
| Project identity and local setup | The Project is the durable boundary connecting code, environment, data, and deployment | `pod_manager.views.core.ProjectViewSet` and `ProjectBranchViewSet` | `mainsequence.cli.cli` project search, validate-name, create, set-up-locally, current, and environment detection | 1 | Exact name, UID, owner/environment, local path, branch, commit, clean/known dirty state | Required; implemented; verify per run |
| Authentication and authority | The learner acts as an authenticated user and each mutation requires permission | Current API authentication and per-resource permission classes | CLI login/session handling, project `.env`, client auth headers, and caller-visible auth errors | 1 and every backend-facing checkpoint | Sanitized successful identity check plus one documented auth/permission failure and recovery | Required; implemented; verify per run |
| Project synchronization and Git effects | Sync prepares a versioned source revision and changes Git/backend-visible state | ProjectBranch tag/repository reconciliation behavior | `mainsequence.cli.cli.project_sync` and its preflight, dependency, commit, tag, and push behavior | 8 | Dry-run or explicit preflight, before/after Git state, pushed commit and tag; no unrelated files included | Required; implemented; verify per run |
| Asset MetaTable contract | A MetaTable is the governed, stable table identity for the two tutorial assets | `ts_manager.views.meta_tables.MetaTableViewSet`, including managed-catalog and execution actions | `PlatformManagedMetaTable`, migration provider APIs, compiled SQL, and `MetaTable.execute_operation` | 3 | Active MetaTable UID, canonical identifier, physical identity, two deterministic rows, and interpreted query result | Required; implemented; verify per run |
| MetaTable migration lifecycle | The SDK prepares the contract while Alembic changes the physical schema and the backend finalizes the catalog | `MetaTableViewSet.reserve_managed`, `finalize_managed`, and migration-connection behavior | `mainsequence.cli.migrations` and `mainsequence.meta_tables.migrations` | 3 | Current/revision/upgrade result as applicable, active catalog state, and repeat-run result | Required; implemented; verify per run |
| DailyPrice DataNode | A DataNode is the repeatable process that publishes or updates the daily-price table | `TimeIndexMetaTableViewSet` and local-time-series update APIs | `DataNode`, `DataNodeConfiguration`, storage model, run lifecycle, and update statistics | 4 | Successful update, canonical storage identifier, expected deterministic rows, update identity, and safe second run | Required; implemented; verify per run |
| Inspection and governed reads | Published data is consumed through its table contract, not by importing producer code | MetaTable lookup and governed execution/query behavior | MetaTable CLI inspection and `APIDataNode.build_from_identifier` | 4 through 7 | CLI detail/list evidence and APIDataNode query returning the documented rows | Required; implemented; verify per run |
| Read permission | Sharing the data product means granting access to its published MetaTable | Shareable-resource access behavior on MetaTable views | MetaTable can-view/add-to-view/remove-from-view CLI or equivalent supported SDK workflow | 5 | Selected test subject, before/after access result, successful read, and permission removal evidence | Required; implemented; verify per run |
| FastAPI consumer and authenticated context | An API is a consumer layer over the published contract; request context is not authentication by itself | Project-resource/release APIs and the platform request-authentication boundary | `APIDataNode`, `LoggedUserContextMiddleware`, FastAPI project-resource commands | 6 and 9 | Local `/health`, documented authenticated or deliberately unauthenticated local behavior, `/prices` rows, discovered resource, and release | Required; implemented; verify per run |
| Streamlit consumer | A dashboard reads the same published data without rebuilding the producer | Project-resource and ResourceRelease behavior | `APIDataNode` read path and dashboard project-resource commands | 7 and 9 | Local rendered data, canonical identifier, discovered dashboard resource, and release | Required; implemented; verify per run |
| Image, Job, and JobRun | An image freezes runnable code; a Job declares execution; a JobRun is one observable attempt | `ProjectImageViewSet`, `JobViewSet`, and `JobRunViewSet` | project images/jobs/job-runs CLI and client models | 9 | Matching commit/image, Job identity and entrypoint, state transitions, terminal success, and sanitized logs | Required; implemented; verify per run |
| Errors, retries, and cleanup | Failures are observable states with a safe recovery path; reruns must not duplicate the tutorial incorrectly | Current validation, conflict, permission, and asynchronous-state behavior for each resource | Caller-visible SDK/CLI errors, timeouts, polling, and idempotent helpers | Every checkpoint and 10 | At least one expected recovery per checkpoint, second-run evidence, permission cleanup, and retained-resource explanation | Required; implemented; verify per run |

During a maintenance run, each row must be expanded with the exact route, HTTP
method, serializer/schema, source file and symbol, SDK call, observed command,
result, and repository revisions. A row is not current merely because the named
class or command exists; the complete request, response, permission, error, and
lifecycle contract must agree.

The matrix also acts as an exclusion check. Backend capabilities outside this
table are not automatically missing from the tutorial. They are missing only if
the promised outcome depends on them or this document adds them to the required
path.

## Section design template

Every tutorial section must answer these questions in order:

1. What are we trying to accomplish?
2. Why does this matter to the learner?
3. What new concept is being introduced?
4. What should the learner do, exactly?
5. What result should appear?
6. What does that result mean?
7. How does the result map to the backend and SDK?
8. What should the learner check if it fails?
9. How does this connect to the next section?

Important code should be explained progressively. The tutorial should show
success output and interpret it, not merely assert that a command passed.

Each required section must also:

- begin with the state produced by the preceding checkpoint;
- name every backend-visible or Git-visible side effect before the learner runs
  the command that causes it;
- use files already present in the self-contained Project or create the complete
  file explicitly;
- show a representative success result and explain which fields matter;
- provide one bounded recovery path for the most likely beginner failure;
- finish with an objective checkpoint that the next section can rely on;
- avoid internal payloads, alternative implementations, and deep theory unless
  they are necessary to complete the promised outcome.

No required instruction may say only that a file “should” perform an operation,
refer to a helper that was not supplied, rely on a workstation-specific absolute
path, or tell the learner to infer an identifier from a previous command without
showing how it is captured and reused.

## Intended learning flow

The one tutorial may be split into pages for readability, but those pages are
sequential checkpoints of one learning experience. They must not call themselves
separate tutorials, introduce unrelated examples, or offer competing paths.

### Checkpoint 0 — orient the learner

- State the daily-price product outcome in plain language.
- Show the complete journey and distinguish local actions from backend/Git
  mutations.
- Define Project, MetaTable, DataNode, consumer, Job, image, resource, and release
  at the level needed to understand the map.
- State prerequisites, authorized environment, expected duration, and cleanup
  policy.
- **Proof:** the learner can identify what will exist at the end and which steps
  change shared state.

### Checkpoint 1 — get or create the canonical Project

- Authenticate and verify the active backend/environment.
- Search for the exact `mainsequence-sdk-tutorial` name.
- Verify and reuse the correct Project or create it through the current supported
  workflow.
- Set it up locally, enter its environment, and verify Project UID, local path,
  branch, commit, SDK version, and repository state.
- **Proof:** the documented identity block matches the backend Project and local
  checkout.

### Checkpoint 2 — inspect the supplied product

- Show the complete Project tree and identify the single source for canonical
  identifiers.
- Introduce the two deterministic sample assets and show which supplied files
  implement migrations, the DataNode, API, dashboard, Job entrypoint, and tests.
- Explain producer versus consumer before any code runs.
- **Proof:** every later file reference exists inside the Project and every
  dependency is declared.

### Checkpoint 3 — create the Asset table contract

- Explain the small portion of MetaTable and migration behavior needed for this
  example.
- Run the supported migration workflow and verify both the physical schema and
  active backend catalog entry.
- Seed exactly the supplied deterministic asset rows through the governed
  operation.
- **Proof:** the canonical Asset MetaTable identifier resolves and a documented
  query returns the two expected rows.

### Checkpoint 4 — publish daily prices with one DataNode

- Explain configuration, storage, update, and update identity using the supplied
  `DailyPrice` implementation.
- Run the launcher once, inspect its update record and table, and interpret the
  generated rows.
- Run it a second time and explain the intended repeat-run behavior.
- **Proof:** the canonical daily-price identifier resolves, expected rows exist,
  and the update state is observable.

### Checkpoint 5 — inspect and share the published data

- Read the table through the supported CLI and `APIDataNode` consumer path.
- Inspect, grant, verify, and later remove one read permission for the authorized
  test user or team. Never use a hard-coded user ID.
- Explain why the permission applies to the published MetaTable rather than the
  Python DataNode class.
- **Proof:** the consumer receives the expected rows and the before/after grant,
  successful read, and permission-removal evidence is recorded.

### Checkpoint 6 — expose the same data through FastAPI

- Run the supplied API locally.
- Verify `/health` without pretending that it validates platform data access.
- Verify `/prices` against the canonical daily-price identifier.
- Explain the difference between platform-authenticated deployed requests and
  local requests; do not imply that request-context middleware authenticates a
  caller.
- **Proof:** documented requests produce the documented response shape and the
  response contains the same tutorial data.

### Checkpoint 7 — visualize the same data in Streamlit

- Run the supplied dashboard locally with no external helper files.
- Identify the `APIDataNode` read path and show that it uses the same canonical
  identifier as FastAPI.
- Interpret one chart and one table rather than teaching Streamlit application
  architecture.
- **Proof:** the dashboard renders the expected assets/prices from the published
  table.

### Checkpoint 8 — prepare a versioned deployment

- Explain every dependency, Git, tag, push, and backend-visible effect of project
  sync before running it.
- Inspect the exact change set, run the supported preflight or dry-run when
  available, synchronize the Project, and create or select the image matching
  the pushed commit.
- **Proof:** the recorded commit, tag, image, and ProjectBranch all refer to the
  intended tutorial revision and no unrelated file entered the commit.

### Checkpoint 9 — schedule and deploy the product

- Create one Job for the canonical launcher, trigger it, observe state changes,
  and inspect sanitized terminal logs.
- Discover the supplied API and dashboard resources from the same pushed commit.
- Create their releases through the current supported SDK/CLI workflow and
  verify the release-to-resource-to-image relationship.
- **Proof:** one JobRun reaches the expected terminal success state and both
  consumers resolve the same daily-price product from matching releases.

### Checkpoint 10 — explain, repeat, and clean up

- Reconstruct the complete Project → MetaTable → DataNode → Job/Image →
  API/Dashboard relationship in beginner language.
- State which resources are durable, which test state is safe to reuse, and which
  temporary grants must be removed.
- Run the documented repeat check and cleanup steps without deleting the durable
  tutorial Project automatically.
- Link advanced capabilities only after declaring that the required tutorial is
  complete.
- **Proof:** all final resource identities and revisions are recorded, the
  permission cleanup is verified, and a fresh learner can state what the SDK and
  backend each did.

The flow must not introduce a backend or SDK term only after the learner has
already needed it.

## Three review gates

### Gate A — execution correctness

Pass only when the complete tutorial runs in order from the documented clean
state of the `mainsequence-sdk-tutorial` Project, with every required safe step
and expected output verified.

Passing evidence must show that:

- the exact Project identity, local association, repository revision, SDK
  version, and backend environment were verified before execution;
- every referenced file exists inside the Project and every dependency comes
  from its declarations;
- every required command and code path completed successfully in sequence;
- every checkpoint produced the documented object, state, row, response, chart,
  log, or release and the evidence records its public identity;
- asynchronous image, JobRun, and release operations were observed through a
  terminal success or failure state rather than assumed successful after
  submission;
- a second run produced the documented idempotent or incremental result;
- cleanup removed temporary permission grants and did not delete durable state
  without explicit authority;
- no workstation-specific path, undeclared environment variable, hidden file,
  private data, or maintainer `.work/` artifact was required.

A documentation build, unit test, mocked response, or successful individual
chapter cannot substitute for the complete ordered run.

### Gate B — backend and concept alignment

Pass only when:

- the traceability matrix covers every tutorial operation and promised concept;
- backend-facing SDK operations match current routes, schemas, auth, errors,
  serialization, and lifecycle behavior;
- the tutorial's terminology and mental model agree with the authoritative
  contract and current source evidence;
- intentionally unsupported or out-of-scope behavior is explicit;
- every canonical identity agrees across migrations, DataNode, CLI queries,
  permissions, API, dashboard, Job, and tests;
- external effects, long-running states, and permission boundaries are described
  before the learner encounters them;
- no raw backend request is taught when the required supported workflow is an
  SDK/CLI operation;
- no stale capability, hidden backend assumption, misleading abstraction, or
  unresolved required contract remains.

The gate fails when an example happens to work through an accidental default or
private implementation detail that the public contract does not guarantee.

### Gate C — beginner comprehension

Pass only when a cold reader can understand the purpose, action, expected result,
meaning, and recovery path for every required section. This gate applies to both
technical execution and concept alignment.

Passing evidence must show that a reviewer who did not author the tutorial can:

- state the promised product and identify the current checkpoint;
- explain each new term before using it;
- follow the instructions without inventing a filename, identifier, permission
  subject, environment variable, or missing intermediate step;
- compare the actual result with a representative expected result and identify
  the fields that matter;
- recover from the most likely auth, permission, migration, missing-data,
  long-running-operation, and identifier failures using the documented steps;
- distinguish local execution from shared backend, Git, deployment, and
  permission changes;
- explain, at the end, the relationship among the Project, MetaTables, DataNode,
  Job/image, API/dashboard, permissions, and releases without relying on backend
  implementation jargon.

The gate fails if a required section is primarily an internal reference guide,
if it asks the learner to assemble substantial code from fragments, or if its
success depends on expertise that the audience definition explicitly excludes.

The tutorial status is `completed` only when all three gates pass. Otherwise it
is `blocked`, with the failing gate and evidence recorded.

### Documentation integrity requirement

Before the three gates may pass, the complete documentation site must build with
the repository's required strictness. All tutorial navigation and local links
must resolve in the built site, not merely on the source workstation. The home
page, README, and navigation must describe the same one tutorial and present the
same checkpoint order.

## Change rules

- Update the tutorial as one connected teaching artifact.
- Keep the promised outcome stable unless this design specification is updated.
- Add a capability only when it supports the outcome and can be explained at the
  learner's level.
- Treat changed route behavior, fields, enums, defaults, errors, permissions, or
  lifecycle states as alignment work, even when the example still runs.
- Prefer an explicit explanation of an unsupported capability over a misleading
  partial example.
- Keep the canonical example and identities consistent across the Project,
  tutorial, tests, consumers, and maintenance evidence.
- Put implementation depth that does not serve the promised outcome in Knowledge
  or Reference documentation, not in an optional branch inside the tutorial.
- Never describe the sequential pages as separate tutorials.
- Do not add a required tutorial step until the self-contained Project contains
  and verifies the implementation it teaches.
- Keep credentials and private production data out of the Project and evidence.
- Record unresolved uncertainty instead of filling gaps with assumptions.

## Required design-review output

Each maintenance run must return:

- the tutorial promise, audience, prerequisites, and starting/ending states;
- the current concept inventory and traceability matrix;
- Gate A execution results;
- Gate B backend and SDK alignment findings;
- Gate C beginner-comprehension findings;
- intentional exclusions and unresolved required design or contract questions;
- changes made and the evidence supporting each change;
- blockers, owners, and resume conditions.

## Authoritative references

- [Tutorial repository](https://github.com/mainsequence-projects/mainsequence-sdk-tutorial)
- [mainsequence-sdk profile](https://github.com/Main-Sequence-Server-Side/MaintenaceLoops/blob/main/projects/mainsequence-sdk/profile.md)
- [tdag-django ↔ mainsequence-sdk contract](https://github.com/Main-Sequence-Server-Side/MaintenaceLoops/blob/main/cross-project/api-sdk-alignment/contract.md)
- [tutorial maintenance workflow](https://github.com/Main-Sequence-Server-Side/MaintenaceLoops/blob/main/docs/mainsequence-sdk-tutorial-maintenance.md)
