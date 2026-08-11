# MainSequence SDK tutorial

This Project contains one complete beginner tutorial. You will build and operate
one small product: a deterministic daily-price dataset for two sample assets,
then read the same published table from a script, a FastAPI endpoint, and a
Streamlit dashboard.

The tutorial is intentionally one sequence, not a collection of unrelated
examples. Complete the checkpoints in order:

0. learn the product promise and the few concepts used by the flow;
1. confirm this canonical Main Sequence Project;
2. inspect the supplied product and its shared identities;
3. migrate and seed the Asset MetaTable;
4. run the DailyPrice DataNode twice;
5. inspect the published rows and permissions;
6. run the FastAPI consumer;
7. run the Streamlit consumer;
8. prepare a versioned Project revision;
9. create an image, Job, JobRun, and consumer releases;
10. explain the full product and its safe repeat/cleanup behavior.

The complete tutorial and its content-design contract live in this repository:

- [Tutorial](docs/index.md)
- [Tutorial design contract](docs/design-contract.md)

This repository is the only source of truth for tutorial documentation, runnable
files, fixtures, and tutorial-specific tests. Start by preparing the Project and
running its checks:

```bash
uv sync
uv run --env-file .env pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

The repository CI runs the same tests, lint, and strict documentation build.

Do not print or commit `.env`; it contains the local Project binding and may
contain authentication credentials.
