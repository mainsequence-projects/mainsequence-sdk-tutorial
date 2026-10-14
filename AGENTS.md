# Repository instructions

This repository is the canonical, self-contained `mainsequence-sdk-tutorial` CodeRepository: one
continuous beginner tutorial (`docs/index.md`) and the product it builds, from real ETF bars to
measured returns, a contract-bearing FastAPI API, and Command Center. Read the maintainer guide
(`docs/maintainers.md`) before changing migrations, workflows, publishing, MetaTables access,
request identity, or teardown.

## Essential rules

- Keep one continuous beginner learning path, written for a learner who knows neither Python nor
  financial engineering.
- Never replace the recorded market fixture with invented or random observations.
- Hosted MetaTables runtimes are migrated only by the workflow's migration Job. Never run
  `metatables migrations upgrade` or `downgrade` without `--local`, and never migrate at startup.
- Never rename a workflow resource key or move it to another workflow file; the maintainer guide
  records the one approved exception.
- Declare durable identities once in `src/mainsequence_sdk_tutorial/contracts.py`.
- Never add credentials, `.env` contents, internal payloads, Organization Environment
  selectors, or workstation-specific paths to source or documentation.
- Route tutorial-owned teardown through `mainsequence-tutorial-test`
  (`docs/integration-testing.md`).

## Validation

```bash
uv run pytest
uv run ruff check .
uv run --group docs mkdocs build --strict
```

## Guidance

- Main Sequence SDK guidance: `.agents/skills/mainsequence/`. Platform skills:
  `.agents/skills/mainsequence_platform/`. Tau: `.agents/skills/ms_tau_sdk/`. MetaTables:
  `.agents/skills/metatables/`.
- Developer docs: `docs/maintainers.md`, `docs/design-contract.md`, and
  `docs/integration-testing.md`.
- In a shell, the `mainsequence-tutorial-helper` CLI reads the same documentation service as the
  Helper's tools.

## The Tutorial Helper

This repository also deploys the MainSequence Tutorial Helper. Its runtime instructions are
`.tau/SYSTEM.md`, and its teaching workflow is `.agents/skills/tutorial-guidance/SKILL.md`; this
file is for developers. Tau loads this file into the Agent's context too, so keep it short and
never put runtime-only instructions here.

- Its tools are the tutorial API's MCP catalogue (`src/mainsequence_sdk_tutorial/tutorial_mcp.py`),
  reached as `tutorial_api__list_tools` and `tutorial_api__call_tool`. Add any new Helper operation
  there, over the same services as the HTTP routes.
- Keep `TAU_EXCLUDE_BASE_TOOLS` and `TAU_EXCLUDE_MAINSEQUENCE_MCP` set to `true` in its workflow
  `env_vars`. `.tau/extensions/tutorial_tools/extension.py` registers tools only when Tau runs
  locally.
- Its only native tools are the personal-news pair in `.tau/extensions/personal_briefing/`
  (checkpoint 11). The maintainer guide records why they stay in Tau and the rules they follow.
