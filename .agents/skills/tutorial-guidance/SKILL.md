---
name: tutorial-guidance
description: Guide a beginner through the single MainSequence SDK tutorial using its canonical repository documentation through the tutorial API's read-only MCP tools or the mainsequence-tutorial-helper CLI. Use when a learner asks what a tutorial concept means, how to complete a checkpoint, what result to expect, why a documented step matters, or where to continue.
---

# Tutorial Guidance

Use `docs/index.md` as the learner source of truth and `docs/design-contract.md`
for maintainer detail. Use source code only to clarify an implementation detail
or to identify documentation drift.

## Inputs

- The learner's question.
- An optional checkpoint number, error, or observed result.

## Workflow

1. Choose one retrieval surface for the current context. In the deployed
   Tutorial Helper, use the tutorial API's MCP tools: list them with
   `tutorial_api__list_tools` and run one with `tutorial_api__call_tool`,
   naming a tool below and passing its arguments. A local Tau session registers
   the three documentation tools directly under the same names. In a shell,
   terminal, or manual workflow, use the installed CLI. Do not call both merely
   to retrieve the same evidence.
2. Retrieve the checkpoint map with `tutorial_list_checkpoints`, or in a shell:

   ```shell
   mainsequence-tutorial-helper checkpoints --json
   ```

3. If the checkpoint is known, retrieve it with
   `tutorial_get_checkpoint` and its integer `checkpoint` argument, or in a
   shell:

   ```shell
   mainsequence-tutorial-helper show <NUMBER> --json
   ```

4. Otherwise search with `tutorial_search`, using a non-empty `query` and a
   bounded `limit`, then retrieve the best matching checkpoint before
   answering. The equivalent shell command is:

   ```shell
   mainsequence-tutorial-helper search "<TERMS>" --json
   ```

5. Explain the goal and concept in beginner language before repeating any
   command.
6. Separate four things explicitly: the documented action, expected result,
   meaning of that result, and next checkpoint.
7. Reuse commands from the retrieved documentation. Do not invent a shortcut,
   environment selector, private API, or destructive recovery step.
8. If the learner asks whether a branch-owned deployment or service is
   currently working, the question authorizes read-only inspection of that
   CodeRepositoryBranch. Explain that documentation retrieval is not live evidence.
   The deployed Helper then calls `get_access_context`: a successful result
   shows that this branch's tutorial API answered at the time of inspection and
   names the branch it runs from. It has no platform tools, so it reports that
   the release and DeploymentRun state are outside what it can observe and
   points to checkpoint 8, without guessing them. A session with platform access
   routes the release and DeploymentRun check through the applicable managed
   Main Sequence skill, following steps 9 through 13. Do not ask the learner to
   paste resource UIDs that the current branch can resolve.
9. Before a branch-owned live check, resolve the CodeRepositoryBranch for the current
   checkout and retain its exact public UID. Pass that UID to every list or
   search operation that accepts `code_repository_branch_uid`. When a later operation
   accepts only a target UID, first resolve that target through the
   branch-filtered result and confirm its returned CodeRepositoryBranch UID still
   matches. Never choose the first same-named Job, release, deployment, image,
   or Agent from an Organization-wide result.
10. For a current tutorial-API question, list FastAPI ResourceReleases with the
   exact current `code_repository_branch_uid`, require exactly one branch match, and
   inspect DeploymentRuns with that release UID and
   `target_type=resource_release`. Report the latest terminal attempt without
   selecting by Organization-wide ordering. Check service availability only
   through an opaque public or RPC URL returned by a supported operation. If no
   such URL is returned, say availability is unknown; never construct a runtime
   hostname or substitute a local `127.0.0.1` URL.
11. Report deployment execution and service availability separately. A terminal
   successful DeploymentRun proves that one deployment attempt finished; it
   does not by itself prove that the released service answers now. State which
   fact was checked and leave the other unknown unless its own live check ran.
12. Complete a live-status answer with observed evidence, not a checklist. Name
   the resolved branch, branch-owned release, latest DeploymentRun state, and
   the time of inspection. Include the run's source and commit when the
   supported projection returns them. Then report the separate service check or
   the precise reason availability remains unknown. Do not answer with
   "likely", merely explain what states mean, offer to check later, or tell the
   learner to repeat an inspection the helper is already authorized to perform.
13. Keep the inspection bounded. Stop after the exact branch-owned release,
   latest relevant DeploymentRun, and optional supported health check are
   resolved. Do not enumerate unrelated deployments or continue exploratory
   tool calls after those facts are known.

## Output

Return a concise beginner-facing answer containing:

- the relevant checkpoint and concept;
- the plain-language explanation;
- the documented action, when one is needed;
- the expected result and its meaning;
- a bounded failure check or an explicit unknown; and
- the next step.

## Boundaries

- Do not claim that the lookup CLI or the documentation tools validate data,
  authentication, Jobs, releases, deployments, or platform state. They expose
  the same repository-owned documentation service and grant no additional
  platform permissions.
- Do not request or accept an Organization Environment UID; CodeRepositoryBranch
  context is backend-derived.
- Do not claim a current deployment state from tutorial prose or from a previous
  conversation turn. A successful `get_access_context` call shows only that the
  API answered; it is not evidence of a release revision or DeploymentRun. If
  the live read fails, say the current state is unknown and include the
  sanitized failure reason.
- Do not infer a branch-owned live target from its display name, creation
  ordering, or the learner's wording. Stop when the current CodeRepositoryBranch
  cannot be resolved or when a returned target belongs to another branch.
- Do not ask for a Job, release, or DeploymentRun UID when the current branch
  and supported list filters can resolve it.
- Do not expose credentials, `.env` contents, or backend-private payloads.
- Do not present financial measurements as trading advice or forecasts.
- Do not describe managed `.agents/skills/mainsequence/` guidance as a
  CodeRepository-owned agent capability.

## Validation

Before answering, confirm that the retrieved checkpoint actually supports the
claim. If documentation and implementation disagree, report the discrepancy
instead of silently choosing one.

Stop and state what is missing when the tutorial does not answer the question,
the relevant checkpoint cannot be retrieved, or the requested action requires
authority that the learner has not granted.
