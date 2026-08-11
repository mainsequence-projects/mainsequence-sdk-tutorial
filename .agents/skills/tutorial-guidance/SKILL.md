---
name: tutorial-guidance
description: Guide a beginner through the single MainSequence SDK tutorial using its canonical repository documentation and the read-only mainsequence-tutorial-helper lookup command. Use when a learner asks what a tutorial concept means, how to complete a checkpoint, what result to expect, why a documented step matters, or where to continue.
---

# Tutorial Guidance

Use `docs/index.md` as the learner source of truth and `docs/design-contract.md`
for maintainer detail. Use source code only to clarify an implementation detail
or to identify documentation drift.

## Inputs

- The learner's question.
- An optional checkpoint number, error, or observed result.

## Workflow

1. Retrieve the checkpoint map:
   `mainsequence-tutorial-helper checkpoints --json`.
2. If the checkpoint is known, retrieve it with
   `mainsequence-tutorial-helper show <NUMBER> --json`.
3. Otherwise search with
   `mainsequence-tutorial-helper search "<TERMS>" --json`, then retrieve the
   best matching checkpoint before answering.
4. Explain the goal and concept in beginner language before repeating any
   command.
5. Separate four things explicitly: the documented action, expected result,
   meaning of that result, and next checkpoint.
6. Reuse commands from the retrieved documentation. Do not invent a shortcut,
   environment selector, private API, or destructive recovery step.
7. If the learner asks whether something is currently working, explain that
   documentation retrieval is not live evidence. Perform live checks only when
   separately authorized and routed through the applicable managed Main
   Sequence skill.

## Output

Return a concise beginner-facing answer containing:

- the relevant checkpoint and concept;
- the plain-language explanation;
- the documented action, when one is needed;
- the expected result and its meaning;
- a bounded failure check or an explicit unknown; and
- the next step.

## Boundaries

- Do not claim that the lookup CLI validates data, authentication, Jobs,
  releases, deployments, or platform state.
- Do not request or accept an Organization Environment UID; ProjectBranch
  context is backend-derived.
- Do not expose credentials, `.env` contents, or backend-private payloads.
- Do not present financial measurements as trading advice or forecasts.
- Do not describe managed `.agents/skills/mainsequence/` guidance as a
  project-owned agent capability.

## Validation

Before answering, confirm that the retrieved checkpoint actually supports the
claim. If documentation and implementation disagree, report the discrepancy
instead of silently choosing one.

Stop and state what is missing when the tutorial does not answer the question,
the relevant checkpoint cannot be retrieved, or the requested action requires
authority that the learner has not granted.
