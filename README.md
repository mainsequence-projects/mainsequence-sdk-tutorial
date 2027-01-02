# Main Sequence SDK and MetaTables tutorial

This repository contains one self-contained beginner tutorial. It builds one connected product:

```text
Yahoo Finance daily ETF bars
        ↓
MetaTables DailyMarketBar updater and published MetaTable
        ↓
DailyMarketMetric updater: returns and realized volatility
        ↓
FastAPI serving the market contracts shared with the Command Center tutorial
        ↕ API-triggered refresh through the existing branch Job and JobRun
        ↕ authenticated WebSocket status for that exact JobRun
        ↕ interactive simulated-price WebSocket for a live graph and table
        ↓
Command Center and other authorized API clients
        ↓
main and development CodeRepositoryBranches with automatic application delivery
        ↓
MainSequence Tutorial Helper using the API's read-only MCP tools
        ↕ the same documentation service backs the helper CLI
        ↕ authenticated FastAPI MCP market snapshot and caller/requester context
MainSequence Market Briefing Assistant uses the learner's Finnhub key saved in Command Center → Main Sequence Foundry → Secrets
```

**Starting your own copy?** Before the first migration or push, follow
[checkpoint 1](docs/index.md#checkpoint-1-identify-your-repository) to set
`CODE_REPOSITORY_NAME` and label your Jobs and Agents. Your repository gets its own namespace,
tables and migration ledger. Keep that name on both branches.

Checkpoint 9 shows the same CodeRepository in two safe working areas: production and development.
Main Sequence assigns each exact CodeRepositoryBranch to its compatible Organization-owned Environment;
the learner never enters an Environment identifier. The API explains that ownership chain and
shows trusted user identity alongside the branch's operating context. After a
tested code update, each branch-owned FastAPI release can move to the new version automatically.
The learner compares the two APIs directly: Jobs, releases, and Harness Agents stay branch-owned.
The independent MetaTables API supplies the data catalog and database. Separate rows and user
preferences require separate configured DataSources; Git branch identity alone does not isolate them.

Install both libraries: `mainsequence` supplies platform identity, Jobs, releases, and agents;
`mainsequence-metatable` supplies the `metatables` Python imports and CLI for tables,
migrations, SQL operations, and time-index updates. Application migration code runs client-side
from this repository; the API authorizes the selected database connection and finalizes table
bindings. Its own system initialization is a separate operation. Checkpoints 3–5 use the packaged local API
with a real SQLite database and `metatables --local` commands; checkpoint 8 explains the hosted
connection required by deployed consumers and Jobs. Hosted databases are migrated only by the
migration Job in the deployment workflow, never by hand and never at application startup.

That release policy is versioned with the CodeRepository under
`.mainsequence/workflows/tutorial-releases.yaml`. The backend validates and applies the file for
the exact CodeRepositoryBranch that was pushed: FastAPI opts in to automatic redeployment, and the
two Agents update automatically. Each push runs the migration Job, populates the market tables,
then deploys the API and both Agents. A failed prerequisite stops that rollout.

Publishing is a plain `git push`; the workflow file decides what deploys. Since SDK 9.0.5,
`mainsequence code-repository sync` only refreshes `uv.lock`, the local environment, and
`requirements.txt` after a dependency change. It does not change the version, commit, tag, or
push. The lock installs `mainsequence-metatable` 0.1.103, which needs a compatible, initialized
MetaTables API in the branch's Environment: against an incompatible API the migration Job fails
before it migrates anything, so the API and Agents stay on their previous revisions. Confirm the
hosted API's version and [namespace layout](docs/maintainers.md#metatables-access) before pushing.
Existing hosted rows are not moved automatically. The migration provider declares the branch’s namespace role; recreated workloads inherit it.

The one FastAPI release carries the ordinary HTTP routes and two WebSocket lessons. A browser
obtains a one-time platform ticket for the exact path, then either observes trusted branch-owned
JobRun status or starts and stops a bounded simulated-price stream for a live graph and recent-price
table. WebSocket support does not add another workflow resource or a second deployment.

Before publishing, configure the [Team roles and watch Secret](docs/index.md#decide-who-can-read-and-who-can-run-a-job).
Market data needs Viewer membership and refreshes need Operator membership.

The API installs the Main Sequence SDK's request identity itself, once, where
`api/tutorial_api/main.py` creates the app, and its routes read the caller with
`User.get_logged_user()`. Every route then needs a verified caller: a released API checks the
caller assertion that Main Sequence signs for it, and a local API checks the request's own Bearer
token, which `mainsequence auth token` supplies for `curl`. The platform launcher refuses to serve
a FastAPI app that has not installed it.

Follow [checkpoint 0](docs/index.md#checkpoint-0-understand-the-coderepository-and-its-skills) to install the
Main Sequence skills locally. The package pins are included, but the generated files stay on your machine.
These skills tell a coding
agent which current platform and SDK contracts govern FastAPI releases,
Command Center connections, Jobs, and releases. The tutorial explains why that context matters
before asking an agent to change the product. The separately copied `.agents/skills/metatables/`
procedures govern tables and updaters.

The first of our two Agents is the MainSequence Tutorial Helper. Its
CodeRepository-owned skill uses the tutorial API's read-only MCP tools in the
deployed agent and the `mainsequence-tutorial-helper` CLI in a shell. Both
interfaces call one shared service that lists, retrieves, and searches sections
of the single tutorial. The CLI gives people a directly runnable command; the
API's MCP endpoint, served at `/mcp` by the same FastAPI process, gives the
deployed agent typed inputs, structured results, and observable tool calls.
Only the Market Briefing Assistant receives the two personal-news tools in checkpoint 11. Neither interface proves live platform state or grants additional
permissions. The helper's release is maintained in the same branch-owned
workflow file rather than through a separate manual build-and-deploy recipe.

Start with the [single tutorial](docs/index.md). The
[maintainer design contract](docs/design-contract.md) defines what the same tutorial must continue
to teach; it is not a second tutorial. Maintainers use the separate
[integration-testing and clean-rebuild procedure](docs/integration-testing.md) to produce
resumable live evidence without placing destructive operations in the beginner path.

Run the local code-quality checks from the CodeRepository root. These checks do not evaluate the live
Main Sequence tutorial and never count as platform evidence:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

Tests use a recorded real-data fixture and never call Yahoo. The tutorial evaluation itself is
always live and contacts the configured backend. A live updater run uses `yfinance`
and therefore needs network access, is intended for education, and remains subject to Yahoo's
availability and terms of use.

Never print or commit `.env`. It holds the backend address used by local SDK commands; the
`mainsequence` CLI keeps the login session in the operating system's credential store, not in
`.env`. It does not select the CodeRepository or branch; Git is the source identity.

