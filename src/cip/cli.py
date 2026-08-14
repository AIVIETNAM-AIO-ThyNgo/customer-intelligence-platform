"""Command-line entry point with no implicit data-source fallback.

This module owns the argument parsing and run orchestration for the
``cip-pipeline`` console script. ``scripts/run_pipeline.py`` is a thin shim that
delegates here, so the installed package never depends on the repository's
``scripts/`` directory (which is not packaged).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from cip.config import RunConfig
from cip.pipeline import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build versioned customer-intelligence evidence artifacts"
    )
    parser.add_argument("--data-source", required=True, choices=("synthetic", "uci"))
    parser.add_argument("--input-path", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--synthetic-customers", type=int, default=2_000)
    parser.add_argument("--bootstrap-samples", type=int, default=500)
    parser.add_argument("--contact-capacity-fraction", type=float, default=0.20)
    parser.add_argument(
        "--recommendation-mode", choices=("replenishment", "discovery"), default="replenishment"
    )
    return parser


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    return build_parser().parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    config = RunConfig(
        data_source=args.data_source,
        input_path=args.input_path,
        output_dir=args.output_dir,
        seed=args.seed,
        synthetic_customers=args.synthetic_customers,
        bootstrap_samples=args.bootstrap_samples,
        contact_capacity_fraction=args.contact_capacity_fraction,
        recommendation_mode=args.recommendation_mode,
    )
    result = run(config=config)
    print(
        json.dumps(
            {"run_id": result["manifest"]["run_id"], "output_dir": str(args.output_dir)}, indent=2
        )
    )


__all__ = ["build_parser", "main", "parse_args"]


if __name__ == "__main__":
    main()
