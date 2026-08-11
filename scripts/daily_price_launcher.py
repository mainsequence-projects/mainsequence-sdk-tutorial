"""Backward entrypoint; use ``market_pipeline_launcher.py`` for new Jobs."""

from mainsequence_sdk_tutorial.operations import run_market_pipeline


def main() -> None:
    result = run_market_pipeline()
    result["entrypoint"] = "legacy; use scripts/market_pipeline_launcher.py"
    print(result)


if __name__ == "__main__":
    main()
