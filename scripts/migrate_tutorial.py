"""Main Sequence Job: apply the tutorial migrations before the API and helper roll out.

The deployment workflow runs this script from the candidate image, so the revisions
it applies are the ones that image ships. A failure stops the rollout and the
previous release keeps serving. Local development runs
``metatables --local migrations upgrade`` instead; nobody migrates a hosted
runtime by hand.
"""

from __future__ import annotations

from metatables import upgrade_application

from mainsequence_sdk_tutorial.contracts import MIGRATION_PROVIDER

# Every provider this repository owns, in dependency order.
PROVIDERS = (MIGRATION_PROVIDER,)


def main() -> None:
    for provider in PROVIDERS:
        result = upgrade_application(provider)
        state = "migrated" if result["migrated"] else "already current"
        print(
            f"{provider}: {result['revision']} ({state}) on {result['data_source_uid']}",
            flush=True,
        )


if __name__ == "__main__":
    main()
