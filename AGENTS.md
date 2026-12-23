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

Install development guidance locally as described in checkpoint 0. Keep generated content
and its connection metadata out of Git; only the three package pins belong in version control.

- Main Sequence SDK guidance: `.agents/skills/mainsequence/`. Platform skills:
  `.agents/skills/mainsequence_platform/`. Tau: `.agents/skills/ms_tau_sdk/`. MetaTables:
  `.agents/skills/metatables/`.
- Developer docs: `docs/maintainers.md`, `docs/design-contract.md`, and
  `docs/integration-testing.md`.
- In a shell, the `mainsequence-tutorial-helper` CLI reads the same documentation service as the
  Helper's tools.

## The tutorial Agents

The Helper teaches the learning path; MainSequence Market Briefing Assistant owns the
requester-bound news exercise. Their runtime skills and prompts live in .tau/skills/ and
.tau/system_prompts/. This root file and .agents/ are development guidance, not runtime context.

- Keep both roles in the single workflow with distinct stable keys, cards and runtime_resources.
- Both use the approved tutorial API MCP catalogue, discovered through tutorial_api__list_tools
  and called with tutorial_api__call_tool. Only the briefing role selects personal_briefing.
- Keep both TAU_EXCLUDE_BASE_TOOLS and TAU_EXCLUDE_MAINSEQUENCE_MCP true. Do not enable
  development resources for these non-coding Agents. Selections are not security sandboxes.
- Keep mainsequence-tutorial-helper as the person's terminal adapter to the shared lookup service.
