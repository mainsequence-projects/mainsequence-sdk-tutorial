# MainSequence SDK tutorial

This repository contains one self-contained beginner tutorial. It builds one connected product:

```text
Yahoo Finance daily ETF bars
        ↓
Main Sequence DailyMarketBar updater and published MetaTable
        ↓
DailyMarketMetric updater: returns and realized volatility
        ↓
FastAPI implementing pinned Command Center SDK contracts
        ↕ API-triggered refresh through the existing branch Job and JobRun
        ↓
Command Center and Streamlit consumers
        ↓
main and development CodeRepositoryBranches with automatic application delivery
        ↓
MainSequence Tutorial Helper backed by the same canonical documentation
```

Checkpoint 10 shows the same CodeRepository in two safe working areas: production and development.
Main Sequence assigns each exact CodeRepositoryBranch to its compatible Organization-owned Environment;
the learner never enters an Environment identifier. The API explains that ownership chain and
shows how the same human can have separate Environment-scoped application preferences. After a
tested code update, each FastAPI release can move to the new version automatically. The `main`
Streamlit dashboard follows tested `main` updates as well, while still allowing the learner to
point it at either branch-owned API and compare the two experiences.

That release policy is versioned with the CodeRepository under
`.mainsequence/workflows/tutorial-releases.yaml`. The backend validates and applies the file for
the exact CodeRepositoryBranch that was pushed: FastAPI and the `main` dashboard opt in to automatic
redeployment, and the Tutorial Helper is declared as an automatically deployed CodeRepository Coding
Agent. `development` declares no dashboard, so its workflow maintains its own Job, API, and
Tutorial Helper without creating a second dashboard.

The CodeRepository is also enriched with CodeRepository-local Main Sequence skills. Those skills tell a coding
agent which current platform and SDK contracts govern MetaTables, TimeIndexTableUpdaters, FastAPI releases,
Command Center connections, Jobs, and releases. The tutorial explains why that context matters
before asking an agent to change the product.

The final CodeRepository surface is the MainSequence Tutorial Helper. Its CodeRepository-owned skill uses the
read-only `mainsequence-tutorial-helper` CLI to list, retrieve, and search sections of the single
tutorial. The command returns documentation evidence; the agent turns that evidence into a clear
beginner explanation. Its release is maintained in the same branch-owned workflow file rather
than through a separate manual build-and-deploy recipe.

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

Never print or commit `.env`. It may contain the backend address and authentication credentials
used by local SDK commands. It does not select the CodeRepository or branch; Git is the source
identity.
