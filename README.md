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

The detailed checkpoint instructions live in
`docs/mainsequence-sdk-tutorial.md`. Start there:

```bash
uv sync
uv run --env-file .env pytest
```

Do not print or commit `.env`; it contains the local Project binding and may
contain authentication credentials.
