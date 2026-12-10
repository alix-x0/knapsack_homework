0/1 KNAPSACK - EXPERIMENTAL PROTOCOL (PYTHON)

Files:
- brute_force.py
- backtracking.py
- divide_conquer.py
- greedy.py
- dynamic_prog.py
- instance_generator.py
- verification.py
- experiment_protocol.py
- main.py
- run_experiments.py
- test_protocol.py

Single-instance execution (using the experimental protocol):
python main.py --level easy --n 10 --seed 1 --algorithm all

Run one algorithm:
python main.py --level easy --n 10 --seed 1 --algorithm greedy

Optional flags for main.py:
--timeout 1800          Maximum time per run in seconds (default: 1800)
--memory-limit-mb N     Optional DP memory guard limit in MiB
--repetitions 5         Repetitions for sub-second runs (minimum: 5)
--csv path/to/out.csv   Append results to a CSV file
--env-report path.md    Save hardware/software environment report

Batch experimental sweep (all protocol features):
python run_experiments.py --algorithms brute_force backtracking divide_conquer greedy dynamic_prog --levels easy medium hard --n-values 10 15 20 --seeds 1 2 --csv results/experimental_results.csv

Run validation tests:
python -m unittest discover -s . -p "test_*.py" -v

Available algorithms:
brute_force, backtracking, divide_conquer, greedy, dynamic_prog

Protocol notes:
- Official timeout is 1800 seconds (30 minutes) enforced via multiprocessing.terminate().
- Dynamic programming runs through a pre-allocation memory guard (MEMOUT) and
  catches MemoryError/OverflowError safely.
- Runs under 1 second are repeated 5 times and report the median perf_counter() time.
- peak_memory is recorded in MiB using OS process peak working set / max RSS.
- Greedy optimality gap (%) is calculated against the exact OPT for the same
  (level, n, seed, W).
- Timeout propagation skips larger n values for the same (algorithm, level)
  after an initial TIMEOUT.
