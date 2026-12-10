import argparse
import time
from pathlib import Path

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
    run_experiments,
    run_with_protocol,
    save_environment_report,
)
from instance_generator import generate
from verification import verify


def _print_phase_breakdown(
    gen_time: float,
    exec_time: float,
    verify_output_time: float,
    total_time: float,
) -> None:
    """Print end-to-end runtime split into generation, execution, and verification/output."""
    phases = [
        ("Instance generation", gen_time),
        ("Algorithm execution", exec_time),
        ("Verification and output", verify_output_time),
    ]
    dominant_name, dominant_val = max(phases, key=lambda item: item[1])
    denom = total_time if total_time > 0 else 1.0

    print("=== End-to-End Runtime Breakdown ===")
    for label, duration in phases:
        pct = (duration / denom) * 100.0
        print(f"({label}): {duration:.6f} s ({pct:.2f}%)")
    print(f"Total end-to-end runtime: {total_time:.6f} s")
    print(f"Dominant phase: {dominant_name} ({dominant_val:.6f} s)")


def main():
    parser = argparse.ArgumentParser(
        description="Run Knapsack algorithms on a single instance or a full benchmark under the experimental protocol."
    )
    parser.add_argument("--level", default="easy", choices=["easy", "medium", "hard"])
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--algorithm", default="all")
    parser.add_argument(
        "--timeout",
        "--time-limit",
        dest="timeout",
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
        help="CSV path to write/append results (defaults to results.csv in --benchmark mode).",
    )
    parser.add_argument(
        "--env-report",
        default=None,
        help="Optional Markdown path to save collected hardware/software info.",
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Run the full benchmark sweep and write results to results.csv (or --csv).",
    )
    parser.add_argument(
        "--levels",
        nargs="+",
        default=["easy", "medium", "hard"],
        choices=["easy", "medium", "hard"],
        help="Levels to run in --benchmark mode.",
    )
    parser.add_argument(
        "--n-values",
        nargs="+",
        type=int,
        default=[10, 15, 20, 25],
        help="Item counts to run in --benchmark mode.",
    )
    parser.add_argument(
        "--seeds",
        nargs="+",
        type=int,
        default=[1, 2, 3],
        help="Seeds to run in --benchmark mode.",
    )
    args = parser.parse_args()

    memory_limit_bytes = (
        int(args.memory_limit_mb * 1024 * 1024)
        if args.memory_limit_mb is not None
        else None
    )

    if args.benchmark:
        csv_target = Path(args.csv) if args.csv else Path("results.csv")
        algos = list(ALGORITHMS.keys()) if args.algorithm == "all" else [args.algorithm]
        t_bench_start = time.perf_counter()
        results = run_experiments(
            algorithms=algos,
            levels=args.levels,
            n_values=args.n_values,
            seeds=args.seeds,
            csv_path=csv_target,
            timeout_seconds=args.timeout,
            memory_limit_bytes=memory_limit_bytes,
            repetitions=args.repetitions,
            env_md_path=Path(args.env_report) if args.env_report else None,
        )
        bench_elapsed = time.perf_counter() - t_bench_start
        print(f"Benchmark completed: {len(results)} records written to {csv_target}")
        print(f"Total benchmark runtime: {bench_elapsed:.6f} s")
        return

    t_total_start = time.perf_counter()

    if args.env_report:
        env_info = collect_environment_info()
        save_environment_report(env_info, markdown_path=args.env_report)

    # (a) Instance generation
    t_gen_start = time.perf_counter()
    weights, values, capacity = generate(args.n, args.level, args.seed)
    gen_time = time.perf_counter() - t_gen_start

    names = list(ALGORITHMS.keys()) if args.algorithm == "all" else [args.algorithm]

    # (b) Algorithm execution
    t_exec_start = time.perf_counter()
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
    exec_time = time.perf_counter() - t_exec_start

    # (c) Verification and output
    t_vo_start = time.perf_counter()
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

        verified = None
        if res.status == STATUS_OK and res.best_value is not None and res.chosen_items is not None:
            verified = verify(weights, values, capacity, (res.best_value, res.chosen_items))
            res.valid = verified

        solution_size = len(res.chosen_items) if res.chosen_items is not None else "N/A"
        print(res.algorithm)
        print("Status:", res.status)
        print("Best value:", res.best_value if res.best_value is not None else "N/A")
        print("Solution size:", solution_size)
        print("Chosen items:", res.chosen_items if res.chosen_items is not None else "N/A")
        print(
            "Elapsed time:",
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
        print("Valid:", verified if verified is not None else "N/A")
        if res.execution_note:
            print("Note:", res.execution_note)
        print()

    if args.csv and results:
        append_results_to_csv(args.csv, results)

    verify_output_time = time.perf_counter() - t_vo_start
    total_time = time.perf_counter() - t_total_start

    _print_phase_breakdown(gen_time, exec_time, verify_output_time, total_time)


if __name__ == "__main__":
    main()
