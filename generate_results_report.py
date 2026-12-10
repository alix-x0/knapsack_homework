"""Generate summary tables, verification report, and plots from experimental_results.csv."""

from __future__ import annotations

import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ALGO_ORDER = ("brute_force", "backtracking", "divide_conquer", "dynamic_prog", "greedy")
EXACT_ALGOS = ("brute_force", "backtracking", "divide_conquer", "dynamic_prog")
LEVEL_ORDER = ("easy", "medium", "hard")

ALGO_LABELS = {
    "brute_force": "Brute Force",
    "backtracking": "Backtracking",
    "divide_conquer": "Divide & Conquer",
    "dynamic_prog": "Dynamic Prog (2D)",
    "greedy": "Greedy",
}

ALGO_COLORS = {
    "brute_force": "#d62728",
    "backtracking": "#ff7f0e",
    "divide_conquer": "#9467bd",
    "dynamic_prog": "#1f77b4",
    "greedy": "#2ca02c",
}

ALGO_MARKERS = {
    "brute_force": "o",
    "backtracking": "s",
    "divide_conquer": "^",
    "dynamic_prog": "D",
    "greedy": "v",
}

LEVEL_COLORS = {
    "easy": "#2ca02c",
    "medium": "#1f77b4",
    "hard": "#d62728",
}


def load_latest_records(csv_path: Path) -> tuple[int, dict[tuple[str, str, int, int], dict[str, Any]]]:
    """Load CSV and keep the latest record per (algorithm, level, n, seed)."""
    with csv_path.open("r", newline="", encoding="utf-8") as fh:
        raw_rows = list(csv.DictReader(fh))

    latest: dict[tuple[str, str, int, int], dict[str, Any]] = {}
    for row in raw_rows:
        key = (row["algorithm"], row["level"], int(row["n"]), int(row["seed"]))
        latest[key] = row

    return len(raw_rows), latest


def _format_runtime(seconds: float) -> str:
    """Format runtime cleanly without collapsing sub-millisecond values to zero."""
    if seconds >= 100:
        return f"{seconds:.2f}"
    if seconds >= 1:
        return f"{seconds:.4f}"
    if seconds >= 1e-3:
        return f"{seconds:.6f}"
    return f"{seconds:.3e}"


def aggregate_mean_runtimes(
    latest: dict[tuple[str, str, int, int], dict[str, Any]],
) -> dict[tuple[str, str, int], tuple[str, float | None, str]]:
    """Aggregate mean runtime and status per (level, algorithm, n)."""
    grouped: dict[tuple[str, str, int], list[dict[str, Any]]] = defaultdict(list)
    for (algo, level, n, _seed), row in latest.items():
        grouped[(level, algo, n)].append(row)

    summary: dict[tuple[str, str, int], tuple[str, float | None, str]] = {}
    for key, rows in grouped.items():
        statuses = [r["status"] for r in rows]
        unique_statuses = set(statuses)
        if unique_statuses == {"OK"}:
            mean_t = statistics.mean(float(r["time"]) for r in rows)
            summary[key] = ("OK", mean_t, _format_runtime(mean_t))
        elif "OK" not in unique_statuses and len(unique_statuses) == 1:
            st = next(iter(unique_statuses))
            summary[key] = (st, None, st)
        else:
            ok_times = [float(r["time"]) for r in rows if r["status"] == "OK" and r["time"]]
            mean_t = statistics.mean(ok_times) if ok_times else None
            non_ok = "/".join(sorted(s for s in unique_statuses if s != "OK"))
            label = f"{_format_runtime(mean_t)} ({non_ok})" if mean_t is not None else non_ok
            summary[key] = ("MIXED", mean_t, label)

    return summary


def build_level_table_md(
    level: str,
    n_values: list[int],
    summary: dict[tuple[str, str, int], tuple[str, float | None, str]],
) -> str:
    """Build a Markdown table of mean runtime (s) per algorithm and n for one level."""
    lines = [
        f"### Level: `{level}` (Mean Runtime in Seconds Across 3 Seeds)",
        "",
        "| n | " + " | ".join(ALGO_LABELS[a] for a in ALGO_ORDER) + " |",
        "|---:|" + "|".join("---:" for _ in ALGO_ORDER) + "|",
    ]
    for n in n_values:
        cells = []
        for algo in ALGO_ORDER:
            entry = summary.get((level, algo, n))
            cells.append(entry[2] if entry else "N/A")
        lines.append(f"| {n} | " + " | ".join(cells) + " |")
    lines.append("")
    return "\n".join(lines)


def build_largest_n_table_md(
    latest: dict[tuple[str, str, int, int], dict[str, Any]],
) -> str:
    """Build Table 3: largest n solved within 30 minutes per exact algorithm and level."""
    lines = [
        "## 3. Largest $n$ Solved Within 30 Minutes (Exact Algorithms)",
        "",
        "| Algorithm | `easy` | `medium` | `hard` | Notes |",
        "|---|---:|---:|---:|---|",
    ]
    max_tested = max(n for (_a, _l, n, _s) in latest)
    for algo in EXACT_ALGOS:
        row_cells = []
        for level in LEVEL_ORDER:
            ok_ns = [
                n
                for (a, l, n, _s), r in latest.items()
                if a == algo and l == level and r["status"] == "OK"
            ]
            max_n = max(ok_ns) if ok_ns else None
            if max_n == max_tested:
                row_cells.append(f"{max_n} (max tested)")
            else:
                row_cells.append(str(max_n) if max_n is not None else "None")

        if algo == "brute_force":
            note = "Exceeds 1800s at n=30 on all levels"
        elif algo == "backtracking":
            note = "Exceeds 1800s at n=35 (easy/hard) and n=50 (medium)"
        elif algo == "divide_conquer":
            note = "Solves n=50 (~382-900s); hits 1800s at n=100"
        else:
            note = "Solves n=100 on easy/medium; MEMOUT on hard at n>=30"

        lines.append(f"| {ALGO_LABELS[algo]} | " + " | ".join(row_cells) + f" | {note} |")
    lines.append("")
    return "\n".join(lines)


def build_easy_verification_table_md(
    latest: dict[tuple[str, str, int, int], dict[str, Any]],
    n_values: list[int],
    seeds: list[int],
) -> tuple[str, int]:
    """Build Table 4: Easy-level exact algorithm verification table."""
    lines = [
        "## 4. Verification Table (`easy` Level Exact Algorithms)",
        "",
        "All exact algorithms that complete (`OK`) on the same `(n, seed)` instance must produce the identical optimal value.",
        "",
        "| n | seed | W | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog | Status |",
        "|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    mismatches = 0
    checked_instances = 0

    for n in n_values:
        for seed in seeds:
            checked_instances += 1
            cells = []
            ok_values: set[int] = set()
            capacity_val = ""
            for algo in EXACT_ALGOS:
                rec = latest.get((algo, "easy", n, seed))
                if rec is None:
                    cells.append("N/A")
                    continue
                if not capacity_val:
                    capacity_val = rec["W"]
                if rec["status"] == "OK":
                    ok_values.add(int(rec["best_value"]))
                    cells.append(rec["best_value"])
                else:
                    cells.append(rec["status"])

            if len(ok_values) <= 1:
                verdict = f"MATCH ({next(iter(ok_values))})" if ok_values else "NO_OK"
            else:
                mismatches += 1
                verdict = f"MISMATCH ({sorted(ok_values)})"

            lines.append(
                f"| {n} | {seed} | {capacity_val} | " + " | ".join(cells) + f" | {verdict} |"
            )

    summary_line = (
        f"\n**Verification Result:** Checked {checked_instances} `(n, seed)` instances on `easy`; "
        f"**{mismatches} mismatches** found.\n"
    )
    return "\n".join(lines) + "\n" + summary_line, mismatches


def plot_runtime_vs_n_per_level(
    n_values: list[int],
    summary: dict[tuple[str, str, int], tuple[str, float | None, str]],
    plots_dir: Path,
) -> list[Path]:
    """Generate per-level and combined runtime vs n plots (log-scale y-axis)."""
    saved: list[Path] = []

    for level in LEVEL_ORDER:
        fig, ax = plt.subplots(figsize=(8.2, 5.0), dpi=160)
        for algo in ALGO_ORDER:
            xs, ys = [], []
            for n in n_values:
                entry = summary.get((level, algo, n))
                if entry and entry[1] is not None and entry[1] > 0:
                    xs.append(n)
                    ys.append(entry[1])
            if xs:
                ax.plot(
                    xs,
                    ys,
                    marker=ALGO_MARKERS[algo],
                    color=ALGO_COLORS[algo],
                    linewidth=2.0,
                    markersize=6,
                    label=ALGO_LABELS[algo],
                )

            # Mark first TIMEOUT/MEMOUT point cleanly on the plot.
            for n in n_values:
                entry = summary.get((level, algo, n))
                if entry and entry[0] in ("TIMEOUT", "MEMOUT"):
                    y_pos = 1800.0 if entry[0] == "TIMEOUT" else (ys[-1] if ys else 1.0)
                    marker_sym = "x" if entry[0] == "TIMEOUT" else "^"
                    ax.scatter(
                        [n],
                        [y_pos],
                        color=ALGO_COLORS[algo],
                        marker=marker_sym,
                        s=65,
                        zorder=5,
                    )
                    break

        ax.axhline(1800.0, color="#555555", linestyle="--", linewidth=1.2, label="Timeout Limit (1800 s)")
        ax.set_yscale("log")
        ax.set_xlabel("Number of items (n)")
        ax.set_ylabel("Mean Runtime (s, log scale)")
        ax.set_title(f"Runtime vs n — {level.capitalize()} Level")
        ax.set_xticks(n_values)
        ax.grid(True, which="both", linestyle=":", alpha=0.55)
        ax.legend(loc="best", fontsize=8.5)
        fig.tight_layout()

        out_path = plots_dir / f"runtime_vs_n_{level}.png"
        fig.savefig(out_path)
        plt.close(fig)
        saved.append(out_path)

    # Combined 1x3 figure
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.8), dpi=160, sharey=True)
    for ax, level in zip(axes, LEVEL_ORDER):
        for algo in ALGO_ORDER:
            xs, ys = [], []
            for n in n_values:
                entry = summary.get((level, algo, n))
                if entry and entry[1] is not None and entry[1] > 0:
                    xs.append(n)
                    ys.append(entry[1])
            if xs:
                ax.plot(
                    xs,
                    ys,
                    marker=ALGO_MARKERS[algo],
                    color=ALGO_COLORS[algo],
                    linewidth=1.8,
                    markersize=5,
                    label=ALGO_LABELS[algo],
                )
        ax.axhline(1800.0, color="#555555", linestyle="--", linewidth=1.1, label="Timeout (1800 s)")
        ax.set_yscale("log")
        ax.set_title(f"{level.capitalize()} Level")
        ax.set_xlabel("n")
        ax.set_xticks(n_values)
        ax.tick_params(axis="x", labelsize=8)
        ax.grid(True, which="both", linestyle=":", alpha=0.5)

    axes[0].set_ylabel("Mean Runtime (s, log scale)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=6, fontsize=8.5, bbox_to_anchor=(0.5, 1.02))
    fig.suptitle("Runtime vs n Across Difficulty Levels (Log Scale)", y=1.08, fontsize=12)
    fig.tight_layout()

    combined_path = plots_dir / "runtime_vs_n_all_levels.png"
    fig.savefig(combined_path, bbox_inches="tight")
    plt.close(fig)
    saved.append(combined_path)
    return saved


def plot_dp_runtime_vs_w_fixed_n(
    latest: dict[tuple[str, str, int, int], dict[str, Any]],
    plots_dir: Path,
) -> Path:
    """Generate runtime vs W for DP at fixed n values (log-scale y and x axes)."""
    fixed_ns = [10, 15, 20, 25]
    n_colors = {10: "#8c564b", 15: "#ff7f0e", 20: "#2ca02c", 25: "#1f77b4"}

    fig, ax = plt.subplots(figsize=(8.4, 5.2), dpi=160)
    for n in fixed_ns:
        points = []
        for (algo, level, nn, _seed), r in latest.items():
            if algo == "dynamic_prog" and nn == n and r["status"] == "OK":
                points.append((int(r["W"]), float(r["time"]), level))
        points.sort(key=lambda item: item[0])
        ws = [p[0] for p in points]
        ts = [p[1] for p in points]
        ax.plot(
            ws,
            ts,
            marker="o",
            color=n_colors[n],
            linewidth=2.0 if n == 25 else 1.5,
            markersize=6 if n == 25 else 4.5,
            label=f"n = {n} (easy / medium / hard)",
        )

    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("Knapsack Capacity W (log scale)")
    ax.set_ylabel("DP Runtime (s, log scale)")
    ax.set_title("Dynamic Programming Runtime vs Capacity W at Fixed n")
    ax.grid(True, which="both", linestyle=":", alpha=0.55)
    ax.legend(loc="best", fontsize=9)
    fig.tight_layout()

    out_path = plots_dir / "dp_runtime_vs_W_fixed_n.png"
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def plot_greedy_gap_vs_n(
    latest: dict[tuple[str, str, int, int], dict[str, Any]],
    n_values: list[int],
    plots_dir: Path,
) -> Path:
    """Generate Greedy optimality gap (%) vs n per level."""
    fig, ax = plt.subplots(figsize=(8.6, 5.2), dpi=160)

    for level in LEVEL_ORDER:
        xs, mean_gaps, min_gaps, max_gaps = [], [], [], []
        for n in n_values:
            gaps = []
            for seed in (1, 2, 3):
                rec = latest.get(("greedy", level, n, seed))
                if rec and rec["status"] == "OK" and rec["optimality_gap"] != "":
                    gaps.append(float(rec["optimality_gap"]))
            if gaps:
                xs.append(n)
                mean_gaps.append(statistics.mean(gaps))
                min_gaps.append(min(gaps))
                max_gaps.append(max(gaps))

        yerr_low = [m - lo for m, lo in zip(mean_gaps, min_gaps)]
        yerr_high = [hi - m for m, hi in zip(mean_gaps, max_gaps)]
        ax.errorbar(
            xs,
            mean_gaps,
            yerr=[yerr_low, yerr_high],
            marker="o",
            color=LEVEL_COLORS[level],
            linewidth=2.0,
            markersize=6,
            capsize=3.5,
            label=f"{level} (mean & min-max across 3 seeds)",
        )

    ax.set_xlabel("Number of items (n)")
    ax.set_ylabel("Greedy Optimality Gap (%)")
    ax.set_title("Greedy Optimality Gap vs n per Difficulty Level")
    ax.set_xticks(n_values)
    ax.set_ylim(bottom=-0.5)
    ax.grid(True, linestyle=":", alpha=0.55)
    ax.legend(loc="best", fontsize=8.8)
    fig.tight_layout()

    out_path = plots_dir / "greedy_gap_vs_n_by_level.png"
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def generate_all(csv_path: Path, report_path: Path, plots_dir: Path) -> None:
    """Generate Markdown report tables and all plots from experimental CSV."""
    plots_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    raw_count, latest = load_latest_records(csv_path)
    n_values = sorted({n for (_a, _l, n, _s) in latest})
    seeds = sorted({s for (_a, _l, _n, s) in latest})
    summary = aggregate_mean_runtimes(latest)

    runtime_plots = plot_runtime_vs_n_per_level(n_values, summary, plots_dir)
    dp_w_plot = plot_dp_runtime_vs_w_fixed_n(latest, plots_dir)
    gap_plot = plot_greedy_gap_vs_n(latest, n_values, plots_dir)

    table_sections = [build_level_table_md(level, n_values, summary) for level in LEVEL_ORDER]
    largest_n_section = build_largest_n_table_md(latest)
    verification_section, mismatches = build_easy_verification_table_md(latest, n_values, seeds)

    report_lines = [
        "# Experimental Results Report",
        "",
        f"- **Source CSV:** `{csv_path.as_posix()}` ({raw_count} raw rows; {len(latest)} unique `(algorithm, level, n, seed)` records from the complete 3-seed sweep)",
        "- **Timeout Limit:** 1800 s (30 minutes)",
        "- **Short-Run Timing:** Median of 5 `perf_counter()` repetitions for runs `< 1 s`; single run for `>= 1 s`",
        "",
        "## 1. Mean Runtime Tables (Per Level)",
        "",
        *table_sections,
        "## 2. Generated Plots",
        "",
        f"- Combined runtime vs $n$ (log-scale y-axis): `{runtime_plots[-1].as_posix()}`",
        *(f"- Runtime vs $n$ ({lvl}, log-scale y-axis): `{p.as_posix()}`" for lvl, p in zip(LEVEL_ORDER, runtime_plots[:-1])),
        f"- DP runtime vs $W$ at fixed $n$ ($n \\in \\{{10, 15, 20, 25\\}}$, log-scale axes): `{dp_w_plot.as_posix()}`",
        f"- Greedy optimality gap (%) vs $n$ per level: `{gap_plot.as_posix()}`",
        "",
        largest_n_section,
        verification_section,
    ]

    report_path.write_text("\n".join(report_lines), encoding="utf-8")
    print(f"Report written to {report_path}")
    print(f"Plots written to {plots_dir}: {len(runtime_plots) + 2} PNG files")
    print(f"Easy verification mismatches: {mismatches}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Knapsack experimental tables and plots.")
    parser.add_argument("--csv", default="results/experimental_results.csv")
    parser.add_argument("--report", default="results/results_report.md")
    parser.add_argument("--plots-dir", default="results/plots")
    args = parser.parse_args()

    generate_all(Path(args.csv), Path(args.report), Path(args.plots_dir))


if __name__ == "__main__":
    main()
