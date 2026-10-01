"""Run the tutorial's data operations through the independent MetaTables API."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys

from .table_connection import configure_tutorial_tables


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true", help="Use the verified local SQLite API.")
    parser.add_argument("--port", type=int, default=8001, help="Loopback port for serve-api.")
    parser.add_argument(
        "action", choices=["migrate", "verify", "seed", "update", "read", "serve-api"]
    )
    args = parser.parse_args(argv)
    configure_tutorial_tables(local=args.local)
    if args.action == "migrate":
        from .migration_operations import apply_tutorial_migrations

        print(json.dumps(apply_tutorial_migrations(), indent=2, default=str))
        return 0
    if args.action == "verify":
        if not args.local:
            parser.error("verify requires --local; it must not write to hosted data.")
        from .local_verification import verify_local_product

        print(json.dumps(verify_local_product(), indent=2, default=str))
        return 0
    if args.action == "serve-api":
        root = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        # A fresh interpreter resolves repository routes before the installed
        # MetaTables service's api package. It inherits the verified transport.
        try:
            return subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "api.tutorial_api.main:app",
                    "--app-dir",
                    root,
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(args.port),
                ],
                cwd=root,
                check=False,
            ).returncode
        except KeyboardInterrupt:
            return 130
    from .fixtures import seed_instruments
    from .operations import inspect_market_data, run_market_pipeline

    operations = {
        "seed": seed_instruments,
        "update": run_market_pipeline,
        "read": inspect_market_data,
    }
    print(json.dumps(operations[args.action](), indent=2, default=str))
    return 0
