import argparse

from experiment_protocol import (
    ALGORITHMS,
    DEFAULT_SHORT_RUN_REPETITIONS,
    DEFAULT_TIMEOUT_SECONDS,
    EXACT_ALGORITHMS,
    STATUS_OK,
    append_results_to_csv,
    collect_environment_info,
    compute_optimality_gap,
    load_existing_opt_map,
    run_with_protocol,
    save_environment_report,
)
from instance_generator import generate


def main():
    parser = argparse.ArgumentParser(
        description="Run Knapsack algorithms on a single instance using the experimental protocol."
    )
    parser.add_argument("--level", default="easy", choices=["easy", "medium", "hard"])
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--algorithm", default="all")
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help="Maximum execution time per run in seconds (default: 1800).",
    )
    parser.add_argument(
        "--memory-limit-mb",
        type=float,
        default=None,
        help="Optional memory limit in MiB for the DP memory guard.",
    )
    parser.add_argument(
        "--repetitions",
        type=int,
        default=DEFAULT_SHORT_RUN_REPETITIONS,
        help="Repetitions for runs finishing under 1 second (minimum: 5).",
    )
    parser.add_argument(
        "--csv",
        default=None,
        help="Optional CSV path to append the recorded results.",
    )
    parser.add_argument(
        "--env-report",
        default=None,
        help="Optional Markdown path to save collected hardware/software info.",
    )
    args = parser.parse_args()

    if args.env_report:
        env_info = collect_environment_info()
        save_environment_report(env_info, markdown_path=args.env_report)

    weights, values, capacity = generate(args.n, args.level, args.seed)
    memory_limit_bytes = (
        int(args.memory_limit_mb * 1024 * 1024)
        if args.memory_limit_mb is not None
        else None
    )

    if args.algorithm == "all":
        names = list(ALGORITHMS.keys())
    else:
        names = [args.algorithm]

    results = []
    for name in names:
        if name not in ALGORITHMS:
            print("Unknown algorithm:", name)
            continue

        res = run_with_protocol(
            algorithm_name=name,
            weights=weights,
            values=values,
            capacity=capacity,
            level=args.level,
            n=args.n,
            seed=args.seed,
            timeout_seconds=args.timeout,
            memory_limit_bytes=memory_limit_bytes,
            repetitions=args.repetitions,
        )
        results.append(res)

    # Determine OPT from exact algorithms in this run or existing CSV for optimality gap.
    opt_value = None
    by_algo = {
        r.algorithm: r.best_value
        for r in results
        if r.algorithm in EXACT_ALGORITHMS and r.status == STATUS_OK and r.best_value is not None
    }
    for exact_algo in EXACT_ALGORITHMS:
        if exact_algo in by_algo:
            opt_value = by_algo[exact_algo]
            break

    if opt_value is None and args.csv:
        known_opt = load_existing_opt_map(args.csv)
        opt_value = known_opt.get((args.level, args.n, args.seed, capacity))

    for res in results:
        if res.algorithm == "greedy" and res.status == STATUS_OK:
            res.optimality_gap = compute_optimality_gap(opt_value, res.best_value)

        print(res.algorithm)
        print("Status:", res.status)
        print("Best value:", res.best_value if res.best_value is not None else "N/A")
        print("Chosen items:", res.chosen_items if res.chosen_items is not None else "N/A")
        print(
            "Time:",
            f"{round(res.time, 6)} seconds" if res.time is not None else "N/A",
        )
        print(
            "Peak memory:",
            f"{round(res.peak_memory, 4)} MiB" if res.peak_memory is not None else "N/A",
        )
        if res.algorithm == "greedy":
            print(
                "Optimality gap:",
                f"{round(res.optimality_gap, 6)}%"
                if res.optimality_gap is not None
                else "N/A",
            )
        print("Valid:", res.valid if res.valid is not None else "N/A")
        if res.execution_note:
            print("Note:", res.execution_note)
        print()

    if args.csv and results:
        append_results_to_csv(args.csv, results)


if __name__ == "__main__":
    main()
