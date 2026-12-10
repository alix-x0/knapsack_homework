# 0/1 Knapsack Deliverables

## Contents
- `knapsack.py` — standalone Python implementation of all 5 algorithms (`brute_force`, `backtracking`, `divide_conquer`, `greedy`, `dynamic_prog`), instance generator (`easy`, `medium`, `hard`), verifier, and full experimental protocol (`1800 s` timeout, DP memory guard, `perf_counter()` 5-repetition median timing, peak memory tracking, Greedy optimality gap, timeout propagation, and CSV logging).
- `results.csv` — complete 360-row experimental dataset (`3 levels × 8 n-values × 3 seeds × 5 algorithms`) collected on this machine under the `1800 s` limit.
- `plots/` — generated log-scale runtime plots, DP runtime vs. $W$ plot, and Greedy optimality gap plot.
- `Report.pdf` & `Report.md` — full 6–10 page report covering implementation notes, tables, figures, theoretical analysis, empirical discussion, and algorithm recommendations per difficulty level.

## Requirements
- Python 3.11+
- `psutil` (`pip install psutil`)

## Run Instructions

### 1. Run a single instance (default: `easy`, `n=10`, `seed=1`, `all` algorithms)
```powershell
python knapsack.py
```

### 2. Run with custom parameters
```powershell
python knapsack.py --level medium --n 20 --seed 1 --algorithm all --time-limit 1800
python knapsack.py --level hard --n 30 --seed 1 --algorithm dynamic_prog --time-limit 1800
```
Outputs value, solution size, chosen items, elapsed time, peak memory, optimality gap (for Greedy), validity check, and the end-to-end phase runtime breakdown (`Instance generation`, `Algorithm execution`, `Verification and output`).

### 3. Run the full benchmark and write to CSV
```powershell
python knapsack.py --benchmark --time-limit 1800 --csv results.csv
```
Or test a fast subset:
```powershell
python knapsack.py --benchmark --levels easy medium --n-values 10 15 20 --seeds 1 2 3 --time-limit 1800 --csv benchmark_sample.csv
```
