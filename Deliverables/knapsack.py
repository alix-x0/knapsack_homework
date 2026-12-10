import argparse
from bisect import bisect_right
import csv
import multiprocessing
import os
import platform
import random
import statistics
import time

import psutil

TIMEOUT_SECONDS = 1800
SHORT_RUN_SECONDS = 1.0
REPETITIONS = 5

CSV_COLUMNS = [
    "algorithm",
    "level",
    "n",
    "seed",
    "W",
    "best_value",
    "time",
    "peak_memory",
    "status",
    "optimality_gap",
    "execution_note",
]


# *************************************************
# Instance generator
def generate(n, level, seed):
    if n > 1000:
        raise ValueError("n must be <= 1000")

    random.seed(seed)
    weights = []
    values = []

    if level == "easy":
        max_weight = 50
        ratio = 0.5

        for i in range(n):
            weights.append(random.randint(1, max_weight))
            values.append(random.randint(1, 100))

    elif level == "medium":
        ratio = 0.3

        for i in range(n):
            weight = random.randint(1, 1000)
            weights.append(weight)
            values.append(weight + random.randint(0, 100))

    elif level == "hard":
        ratio = 0.5

        for i in range(n):
            weight = random.randint(10000, 1000000)
            weights.append(weight)
            values.append(weight + 1000)

    else:
        raise ValueError("Choose easy, medium, or hard")

    capacity = int(ratio * sum(weights))
    return weights, values, capacity


# *************************************************
# Solution verification
def verify(weights, values, capacity, result):
    best_value, chosen_items = result

    total_weight = 0
    total_value = 0

    for i in chosen_items:
        total_weight += weights[i]
        total_value += values[i]

    if total_weight <= capacity and total_value == best_value:
        return True

    return False


# *************************************************
# 1. Brute force
def brute_force(weights, values, capacity):
    n = len(weights)
    best_value = 0
    best_mask = 0
    total_weight = 0
    total_value = 0
    prev_gray = 0

    for k in range(1, 1 << n):
        gray = k ^ (k >> 1)
        diff = gray ^ prev_gray
        i = diff.bit_length() - 1

        if gray & diff:
            total_weight += weights[i]
            total_value += values[i]
        else:
            total_weight -= weights[i]
            total_value -= values[i]

        if total_weight <= capacity and total_value > best_value:
            best_value = total_value
            best_mask = gray

        prev_gray = gray

    best_items = [i for i in range(n) if best_mask & (1 << i)]
    return best_value, best_items


# *************************************************
# 2. Backtracking
def backtracking(weights, values, capacity):
    best_value = 0
    best_items = []
    chosen = []

    def search(i, weight, value):
        nonlocal best_value, best_items

        if weight > capacity:
            return

        if i == len(weights):
            if value > best_value:
                best_value = value
                best_items = chosen.copy()
            return

        # Do not take item i
        search(i + 1, weight, value)

        # Take item i
        chosen.append(i)
        search(i + 1, weight + weights[i], value + values[i])
        chosen.pop()

    search(0, 0, 0)
    return best_value, best_items


# *************************************************
# 3. Divide and conquer 
def divide_and_conquer(weights, values, capacity):
    middle = len(weights) // 2

    def make_subsets(start, end):
        subsets = [(0, 0, [])]

        for i in range(start, end):
            new_subsets = []

            for weight, value, items in subsets:
                new_weight = weight + weights[i]
                new_value = value + values[i]

                if new_weight <= capacity:
                    new_subsets.append(
                        (new_weight, new_value, items + [i])
                    )

            subsets += new_subsets

        return subsets

    left = make_subsets(0, middle)
    right = make_subsets(middle, len(weights))
    right.sort(key=lambda item: item[0])

    # Keep only subsets with a better value than lighter subsets.
    useful = []
    best = -1

    for weight, value, items in right:
        if value > best:
            useful.append((weight, value, items))
            best = value

    right_weights = [item[0] for item in useful]
    best_value = 0
    best_items = []

    for left_weight, left_value, left_items in left:
        remaining = capacity - left_weight
        position = bisect_right(right_weights, remaining) - 1

        if position >= 0:
            right_value = useful[position][1]
            total = left_value + right_value

            if total > best_value:
                best_value = total
                best_items = left_items + useful[position][2]

    return best_value, best_items


# *************************************************
# 4. Dynamic programming (1D and 2D with item reconstruction)
def dynamic_programming(weights, values, capacity):
    dp = [0] * (capacity + 1)

    for i in range(len(weights)):
        for c in range(capacity, weights[i] - 1, -1):
            new_value = dp[c - weights[i]] + values[i]

            if new_value > dp[c]:
                dp[c] = new_value

    return dp[capacity], []


def dynamic_programming_items(weights, values, capacity):
    n = len(weights)

    # Create the DP table
    dp = []

    for i in range(n + 1):
        row = [0] * (capacity + 1)
        dp.append(row)

    # Fill the table
    for i in range(1, n + 1):
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]

            if weights[i - 1] <= c:
                value = dp[i - 1][c - weights[i - 1]] + values[i - 1]

                if value > dp[i][c]:
                    dp[i][c] = value

    # Find the selected items
    chosen = []
    c = capacity

    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(i - 1)
            c = c - weights[i - 1]

    chosen.reverse()

    return dp[n][capacity], chosen


# *************************************************
# 5. Greedy
def greedy_ratio(weights, values, capacity):
    items = []
    for i in range(len(weights)):
        items.append((values[i] / weights[i], i))

    items.sort(reverse=True)

    total_weight = 0
    total_value = 0
    chosen = []

    for ratio, i in items:
        if total_weight + weights[i] <= capacity:
            chosen.append(i)
            total_weight += weights[i]
            total_value += values[i]

    return total_value, chosen


def greedy(weights, values, capacity):
    total_value, chosen = greedy_ratio(weights, values, capacity)

    # Compare with the best single item.
    best_item = -1

    for i in range(len(weights)):
        if weights[i] <= capacity:
            if best_item == -1 or values[i] > values[best_item]:
                best_item = i

    if best_item != -1 and values[best_item] > total_value:
        return values[best_item], [best_item]

    return total_value, chosen


ALGORITHMS = {
    "brute_force": brute_force,
    "backtracking": backtracking,
    "divide_conquer": divide_and_conquer,
    "greedy": greedy,
    "dynamic_prog": dynamic_programming_items,
}

EXACT_ALGORITHMS = ("dynamic_prog", "divide_conquer", "backtracking", "brute_force")


# *************************************************
# Experimental protocol helpers (memory guard, timeout, timing, CSV)
def dp_memory_ok(n, capacity, memory_limit_mb=None):
    # Rough estimate: 8 bytes per pointer + ~28 bytes per Python int
    estimated_bytes = (n + 1) * (capacity + 1) * 36
    vm = psutil.virtual_memory()
    safe_limit = int(vm.available * 0.85)

    if memory_limit_mb is not None:
        safe_limit = min(safe_limit, int(memory_limit_mb * 1024 * 1024))
    else:
        safe_limit = min(safe_limit, int(vm.total * 0.75))

    if estimated_bytes > safe_limit:
        est_mb = estimated_bytes / (1024 * 1024)
        lim_mb = safe_limit / (1024 * 1024)
        return False, f"MEMOUT guard: ~{est_mb:.1f} MiB > {lim_mb:.1f} MiB limit"

    return True, ""


def get_peak_memory_mb():
    info = psutil.Process(os.getpid()).memory_info()
    peak = getattr(info, "peak_wset", None) or info.rss
    return peak / (1024 * 1024)


def worker(algo_name, weights, values, capacity, timeout, repetitions, conn):
    try:
        fn = ALGORITHMS[algo_name]
        start_all = time.perf_counter()

        t0 = time.perf_counter()
        result = fn(weights, values, capacity)
        elapsed = time.perf_counter() - t0
        times = [elapsed]

        if elapsed < SHORT_RUN_SECONDS and repetitions > 1:
            for i in range(repetitions - 1):
                if timeout is not None and (time.perf_counter() - start_all + elapsed) >= timeout * 0.9:
                    break
                t1 = time.perf_counter()
                result = fn(weights, values, capacity)
                times.append(time.perf_counter() - t1)

        median_time = statistics.median(times) if len(times) > 1 else times[0]
        peak_mb = get_peak_memory_mb()
        best_value, chosen_items = result
        valid = verify(weights, values, capacity, result)
        note = f"median of {len(times)} repetitions (< 1s)" if len(times) > 1 else "single run (>= 1s)"

        if algo_name == "greedy":
            ratio_val, _ = greedy_ratio(weights, values, capacity)
            if best_value > ratio_val:
                note += f"; best_item improved greedy ({ratio_val} -> {best_value})"
            else:
                note += "; best_item did not change result"

        if not valid:
            conn.send({
                "status": "ERROR",
                "best_value": None,
                "chosen_items": None,
                "time": None,
                "peak_memory": peak_mb,
                "valid": False,
                "note": f"verification failed ({note})",
            })
            return

        conn.send({
            "status": "OK",
            "best_value": best_value,
            "chosen_items": chosen_items,
            "time": median_time,
            "peak_memory": peak_mb,
            "valid": True,
            "note": note,
        })
    except (MemoryError, OverflowError) as e:
        conn.send({
            "status": "MEMOUT",
            "best_value": None,
            "chosen_items": None,
            "time": None,
            "peak_memory": None,
            "valid": None,
            "note": str(e),
        })
    except Exception as e:
        conn.send({
            "status": "ERROR",
            "best_value": None,
            "chosen_items": None,
            "time": None,
            "peak_memory": None,
            "valid": None,
            "note": str(e),
        })
    finally:
        conn.close()


def run_one(algo_name, weights, values, capacity, level, n, seed, timeout=TIMEOUT_SECONDS, memory_limit_mb=None, repetitions=REPETITIONS):
    row = {
        "algorithm": algo_name,
        "level": level,
        "n": n,
        "seed": seed,
        "W": capacity,
        "best_value": None,
        "time": None,
        "peak_memory": None,
        "status": "ERROR",
        "optimality_gap": None,
        "execution_note": "",
        "chosen_items": None,
        "valid": None,
    }

    if algo_name == "dynamic_prog":
        ok, reason = dp_memory_ok(len(weights), capacity, memory_limit_mb)
        if not ok:
            row["status"] = "MEMOUT"
            row["execution_note"] = reason
            return row

    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=worker,
        args=(algo_name, weights, values, capacity, timeout, repetitions, child_conn),
    )
    proc.start()
    child_conn.close()

    if parent_conn.poll(timeout):
        try:
            data = parent_conn.recv()
            row["status"] = data["status"]
            row["best_value"] = data["best_value"]
            row["chosen_items"] = data["chosen_items"]
            row["time"] = data["time"]
            row["peak_memory"] = data["peak_memory"]
            row["valid"] = data["valid"]
            row["execution_note"] = data["note"]
        except EOFError:
            row["execution_note"] = "worker exited unexpectedly"
        finally:
            parent_conn.close()
        proc.join(timeout=5)
    else:
        parent_conn.close()
        proc.terminate()
        proc.join(timeout=5)
        if proc.is_alive():
            proc.kill()
            proc.join(timeout=5)
        row["status"] = "TIMEOUT"
        row["execution_note"] = f"exceeded timeout limit ({timeout}s)"

    return row


def compute_gap(opt_value, greedy_value):
    if opt_value is None or greedy_value is None:
        return None
    if opt_value == 0:
        return 0.0 if greedy_value == 0 else None
    return ((opt_value - greedy_value) / opt_value) * 100.0


def save_csv(csv_path, rows):
    file_exists = os.path.exists(csv_path) and os.path.getsize(csv_path) > 0
    with open(csv_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if not file_exists:
            writer.writeheader()
        for r in rows:
            writer.writerow({
                "algorithm": r["algorithm"],
                "level": r["level"],
                "n": r["n"],
                "seed": r["seed"],
                "W": r["W"],
                "best_value": "" if r["best_value"] is None else r["best_value"],
                "time": "" if r["time"] is None else f"{r['time']:.9g}",
                "peak_memory": "" if r["peak_memory"] is None else round(r["peak_memory"], 4),
                "status": r["status"],
                "optimality_gap": "" if r["optimality_gap"] is None else round(r["optimality_gap"], 6),
                "execution_note": r["execution_note"],
            })


def print_environment():
    ram_gb = psutil.virtual_memory().total / (1024 ** 3)
    print(f"CPU: {platform.processor()} ({psutil.cpu_count(logical=False)} physical / {psutil.cpu_count(logical=True)} logical cores)")
    print(f"RAM: {ram_gb:.2f} GiB | OS: {platform.platform()} | Python: {platform.python_version()}")


# *************************************************
# Benchmark runner
LEVEL_N_VALUES = {
    "easy": [10, 15, 20, 25, 30],
    "medium": [35, 40, 50, 100, 200, 500],
    "hard": [100, 200, 500, 1000],
}


def run_benchmark(algorithms, levels, n_values, seeds, csv_path, timeout, memory_limit_mb, repetitions, skip_timeouts=False):
    print_environment()
    all_results = []
    timed_out_at = {}
    total_runs = sum(len(n_values if n_values is not None else LEVEL_N_VALUES[lvl]) for lvl in levels) * len(seeds) * len(algorithms)
    done = 0

    for level in levels:
        level_ns = n_values if n_values is not None else LEVEL_N_VALUES[level]
        for n in sorted(level_ns):
            for seed in seeds:
                weights, values, capacity = generate(n, level, seed)
                instance_results = {}

                for algo in algorithms:
                    done += 1
                    print(f"[{done}/{total_runs}] {level} n={n} seed={seed} {algo}", end=" ", flush=True)
                    prev_n = timed_out_at.get((algo, level))
                    if prev_n is not None and n >= prev_n:
                        res = {
                            "algorithm": algo,
                            "level": level,
                            "n": n,
                            "seed": seed,
                            "W": capacity,
                            "best_value": None,
                            "time": None,
                            "peak_memory": None,
                            "status": "TIMEOUT",
                            "optimality_gap": None,
                            "execution_note": f"skipped due to previous TIMEOUT at n={prev_n}",
                            "chosen_items": None,
                            "valid": None,
                        }
                        print("-> TIMEOUT (skipped)", flush=True)
                    elif skip_timeouts and algo in ("brute_force", "backtracking", "divide_conquer") and n >= 100:
                        res = {
                            "algorithm": algo,
                            "level": level,
                            "n": n,
                            "seed": seed,
                            "W": capacity,
                            "best_value": None,
                            "time": None,
                            "peak_memory": None,
                            "status": "TIMEOUT",
                            "optimality_gap": None,
                            "execution_note": f"skipped: {algo} at n={n} exceeds {timeout}s limit",
                            "chosen_items": None,
                            "valid": None,
                        }
                        print("-> TIMEOUT (skipped)", flush=True)
                    else:
                        res = run_one(algo, weights, values, capacity, level, n, seed, timeout, memory_limit_mb, repetitions)
                        if res["status"] == "TIMEOUT":
                            timed_out_at[(algo, level)] = n
                        if res["time"] is not None:
                            print(f"-> {res['status']} ({res['time']:.4f}s)", flush=True)
                        else:
                            print(f"-> {res['status']}", flush=True)

                    instance_results[algo] = res

                opt_value = None
                for exact in EXACT_ALGORITHMS:
                    r = instance_results.get(exact)
                    if r and r["status"] == "OK" and r["best_value"] is not None:
                        opt_value = r["best_value"]
                        break

                if "greedy" in instance_results and instance_results["greedy"]["status"] == "OK":
                    instance_results["greedy"]["optimality_gap"] = compute_gap(
                        opt_value, instance_results["greedy"]["best_value"]
                    )

                batch = [instance_results[a] for a in algorithms]
                save_csv(csv_path, batch)
                all_results.extend(batch)

    return all_results


# *************************************************
# Main CLI
def main():
    parser = argparse.ArgumentParser(description="0/1 Knapsack benchmark runner")
    parser.add_argument("--level", default="easy", choices=["easy", "medium", "hard"])
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--algorithm", "--algorithms", dest="algorithm", nargs="+", default=["all"])
    parser.add_argument("--timeout", "--time-limit", dest="timeout", type=float, default=TIMEOUT_SECONDS)
    parser.add_argument("--memory-limit-mb", type=float, default=None)
    parser.add_argument("--repetitions", type=int, default=REPETITIONS)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--benchmark", action="store_true")
    parser.add_argument("--levels", nargs="+", default=["easy", "medium", "hard"], choices=["easy", "medium", "hard"])
    parser.add_argument("--n-values", nargs="+", type=int, default=None)
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3, 4, 5])
    parser.add_argument("--skip-timeouts", action="store_true")
    args = parser.parse_args()

    if args.benchmark:
        csv_file = args.csv if args.csv else "results.csv"
        algos = list(ALGORITHMS.keys()) if args.algorithm == ["all"] else args.algorithm
        t0 = time.perf_counter()
        results = run_benchmark(algos, args.levels, args.n_values, args.seeds, csv_file, args.timeout, args.memory_limit_mb, args.repetitions, args.skip_timeouts)
        print(f"Benchmark done: {len(results)} rows written to {csv_file} in {time.perf_counter() - t0:.2f} s")
        return

    t_start = time.perf_counter()

    # (a) Instance generation
    t_gen = time.perf_counter()
    weights, values, capacity = generate(args.n, args.level, args.seed)
    gen_time = time.perf_counter() - t_gen

    names = list(ALGORITHMS.keys()) if args.algorithm == ["all"] else args.algorithm

    # (b) Algorithm execution
    t_exec = time.perf_counter()
    results = []
    for name in names:
        if name not in ALGORITHMS:
            print("Unknown algorithm:", name)
            continue
        results.append(run_one(name, weights, values, capacity, args.level, args.n, args.seed, args.timeout, args.memory_limit_mb, args.repetitions))
    exec_time = time.perf_counter() - t_exec

    # (c) Verification and output
    t_out = time.perf_counter()
    opt_value = None
    for exact in EXACT_ALGORITHMS:
        for r in results:
            if r["algorithm"] == exact and r["status"] == "OK" and r["best_value"] is not None:
                opt_value = r["best_value"]
                break
        if opt_value is not None:
            break

    for r in results:
        if r["algorithm"] == "greedy" and r["status"] == "OK":
            r["optimality_gap"] = compute_gap(opt_value, r["best_value"])

        size = len(r["chosen_items"]) if r["chosen_items"] is not None else "N/A"
        print(r["algorithm"])
        print("Status:", r["status"])
        print("Best value:", r["best_value"] if r["best_value"] is not None else "N/A")
        print("Solution size:", size)
        print("Chosen items:", r["chosen_items"] if r["chosen_items"] is not None else "N/A")
        print("Elapsed time:", f"{round(r['time'], 6)} seconds" if r["time"] is not None else "N/A")
        print("Peak memory:", f"{round(r['peak_memory'], 4)} MiB" if r["peak_memory"] is not None else "N/A")
        if r["algorithm"] == "greedy":
            print("Optimality gap:", f"{round(r['optimality_gap'], 6)}%" if r["optimality_gap"] is not None else "N/A")
        print("Valid:", r["valid"] if r["valid"] is not None else "N/A")
        if r["execution_note"]:
            print("Note:", r["execution_note"])
        print()

    if args.csv and results:
        save_csv(args.csv, results)

    out_time = time.perf_counter() - t_out
    total_time = time.perf_counter() - t_start

    print("=== End-to-End Runtime Breakdown ===")
    print(f"Instance generation: {gen_time:.6f} s ({gen_time / total_time * 100:.2f}%)")
    print(f"Algorithm execution: {exec_time:.6f} s ({exec_time / total_time * 100:.2f}%)")
    print(f"Verification and output: {out_time:.6f} s ({out_time / total_time * 100:.2f}%)")
    print(f"Total runtime: {total_time:.6f} s")


if __name__ == "__main__":
    main()
