"""CLI runner for sweeping Knapsack experiments under the full experimental protocol."""

from __future__ import annotations

import argparse
from pathlib import Path

from experiment_protocol import (
    ALGORITHMS,
    DEFAULT_SHORT_RUN_REPETITIONS,
    DEFAULT_TIMEOUT_SECONDS,
    run_experiments,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run batch Knapsack experiments with timeout, memory guard, median timing, and CSV logging."
    )
    parser.add_argument(
        "--algorithms",
        nargs="+",
        default=list(ALGORITHMS.keys()),
        choices=list(ALGORITHMS.keys()),
        help="Algorithms to evaluate (default: all).",
    )
    parser.add_argument(
        "--levels",
        nargs="+",
        default=["easy", "medium", "hard"],
        choices=["easy", "medium", "hard"],
        help="Difficulty levels to run (default: easy medium hard).",
    )
    parser.add_argument(
        "--n-values",
        nargs="+",
        type=int,
        default=[10, 15, 20, 25, 30, 50, 100],
        help="List of item counts n (automatically sorted ascending for timeout propagation).",
    )
    parser.add_argument(
        "--seeds",
        nargs="+",
        type=int,
        default=[1, 2, 3],
        help="Random seeds for reproducibility.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Timeout per run in seconds (official default: 1800).",
    )
    parser.add_argument(
        "--memory-limit-mb",
        type=float,
        default=None,
        help="Optional configured DP memory limit in MiB.",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=DEFAULT_SHORT_RUN_REPETITIONS,
        help="Repetitions for short runs (< 1s), minimum 5 (default: 5).",
    )
    parser.add_argument(
        "--csv",
        default="results/experimental_results.csv",
        help="Output CSV file path (existing results are preserved).",
    )
    parser.add_argument(
        "--env-json",
        default="results/environment_info.json",
        help="Output JSON path for hardware/software environment metadata.",
    )
    parser.add_argument(
        "--env-md",
        default="results/environment_report.md",
        help="Output Markdown path for hardware/software environment report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    memory_limit_bytes = (
        int(args.memory_limit_mb * 1024 * 1024)
        if args.memory_limit_mb is not None
        else None
    )

    results = run_experiments(
        algorithms=args.algorithms,
        levels=args.levels,
        n_values=args.n_values,
        seeds=args.seeds,
        csv_path=Path(args.csv),
        timeout_seconds=args.timeout,
        memory_limit_bytes=memory_limit_bytes,
        repetitions=args.repetitions,
        env_json_path=Path(args.env_json),
        env_md_path=Path(args.env_md),
    )

    counts: dict[str, int] = {}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1

    print(f"Completed {len(results)} experimental records -> {args.csv}")
    print("Status summary:", counts)


if __name__ == "__main__":
    main()
