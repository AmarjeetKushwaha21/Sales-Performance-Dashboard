"""CLI entrypoint for pipeline stages (profile, clean, ddl, load, recon)."""

from __future__ import annotations

import argparse
import sys

from src.cleaning import run_cleaning
from src.oracle_loader import run_ddl, run_load
from src.profiling import run_profiling
from src.reconcile import run_reconcile
from src.utils import load_env, setup_logger

logger = setup_logger(__name__)

STAGES = ("profile", "clean", "ddl", "load", "recon")


def run_stage(stage: str, config_path: str | None = None) -> None:
    """Dispatch execution to the requested pipeline stage."""
    load_env()
    if stage == "profile":
        run_profiling(config_path=config_path)
        return
    if stage == "clean":
        run_cleaning(config_path=config_path)
        return
    if stage == "ddl":
        run_ddl()
        return
    if stage == "load":
        run_load(config_path=config_path)
        return
    if stage == "recon":
        _, passed = run_reconcile(config_path=config_path)
        if not passed:
            raise RuntimeError("Reconciliation failed; see reports/reconciliation_report.md.")
        return
    raise ValueError(f"Unsupported stage: {stage}. Expected one of {STAGES}.")


def main() -> int:
    """Parse CLI arguments and run the requested pipeline stage."""
    parser = argparse.ArgumentParser(description="Sales Performance Dashboard ETL Pipeline")
    parser.add_argument(
        "--stage",
        required=True,
        choices=STAGES,
        help="Pipeline stage to execute.",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Optional path to config.yaml.",
    )
    args = parser.parse_args()
    try:
        run_stage(args.stage, config_path=args.config)
        return 0
    except Exception as exc:
        logger.error("Pipeline stage '%s' failed: %s", args.stage, exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
