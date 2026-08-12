# MainSequence SDK tutorial

This repository contains one self-contained beginner tutorial. It builds one connected product:

```text
Yahoo Finance daily ETF bars
        ↓
Main Sequence DailyMarketBar DataNode and published MetaTable
        ↓
DailyMarketMetric DataNode: returns and realized volatility
        ↓
FastAPI implementing pinned Command Center SDK contracts
        ↓
Command Center and Streamlit consumers
        ↓
main and development ProjectBranches with automatic API-only delivery
        ↓
MainSequence Tutorial Helper backed by the same canonical documentation
```

Checkpoint 10 shows the same Project in two safe working areas: production and development.
Main Sequence selects the correct area from the Git branch; the learner never enters an
environment identifier. After a tested code update, each FastAPI release can move to the new
version automatically. The single Streamlit dashboard stays fixed, so pointing it at each API
makes the difference easy to see.

That release policy is versioned with the Project under
`.mainsequence/workflows/tutorial-releases.yaml`. The backend validates and applies the file for
the exact ProjectBranch that was pushed: FastAPI opts in to automatic redeployment, the `main`
dashboard explicitly remains manual, and the Tutorial Helper is declared as an automatically
deployed Project Coding Agent. `development` declares no dashboard at all.

The Project is also enriched with project-local Main Sequence skills. Those skills tell a coding
agent which current platform and SDK contracts govern MetaTables, DataNodes, FastAPI releases,
Command Center connections, Jobs, and releases. The tutorial explains why that context matters
before asking an agent to change the product.

The final project surface is the MainSequence Tutorial Helper. Its project-owned skill uses the
read-only `mainsequence-tutorial-helper` CLI to list, retrieve, and search sections of the single
tutorial. The command returns documentation evidence; the agent turns that evidence into a clear
beginner explanation. Its release is maintained in the same branch-owned workflow file rather
than through a separate manual build-and-deploy recipe.

Start with the [single tutorial](docs/index.md). The
[maintainer design contract](docs/design-contract.md) defines what the same tutorial must continue
to teach; it is not a second tutorial.

Run the offline quality gates from the Project root:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

Tests use a recorded real-data fixture and never call Yahoo. A live DataNode run uses `yfinance`
and therefore needs network access, is intended for education, and remains subject to Yahoo's
availability and terms of use.

Never print or commit `.env`. It contains the local Project binding and may contain authentication
credentials.
