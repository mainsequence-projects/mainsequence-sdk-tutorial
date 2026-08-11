# Repository instructions

This repository is the canonical, self-contained MainSequence SDK tutorial.

- Keep learner documentation, runnable code, fixtures, assets, and
  tutorial-specific tests in this repository. Do not duplicate the tutorial in
  `mainsequence-sdk`.
- Preserve the single daily-price learning path and checkpoints 0 through 10.
- Keep canonical identities in `src/mainsequence_sdk_tutorial/contracts.py` and
  reuse them from documentation, producers, consumers, Jobs, and tests.
- Never commit `.env`, credentials, private data, or workstation-specific paths.
- Before completing a change, run `uv run pytest`, `uv run ruff check .`, and
  `uv run --group docs mkdocs build --strict`.
- Keep `.github/workflows/verify.yml` aligned with those local verification
  commands.
- Treat SDK and backend behavior as external contracts. Record or escalate their
  defects; do not work around them by teaching private or unsupported behavior.
