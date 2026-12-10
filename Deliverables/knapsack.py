"""Standalone 0/1 Knapsack benchmark and experimental protocol runner.

Includes:
- Algorithms: brute_force, backtracking, divide_and_conquer, greedy, dynamic_programming_items (2D DP),
  and dynamic_programming (1D DP).
- Instance generator (easy, medium, hard) and solution verifier.
- Experimental protocol: 1800s multiprocessing timeout, DP memory guard (MEMOUT),
  perf_counter() median timing (< 1s repeated 5 times), OS peak memory tracking,
  Greedy optimality gap calculation, timeout propagation, and CSV persistence.
"""

from __future__ import annotations

import argparse
import csv
import datetime
import json
import multiprocessing
import os
import platform
import random
import shutil
import statistics
import struct
import subprocess
import sys
import time
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import psutil

DEFAULT_TIMEOUT_SECONDS = 1800
SHORT_RUN_THRESHOLD_SECONDS = 1.0
DEFAULT_SHORT_RUN_REPETITIONS = 5
AVAILABLE_RAM_SAFETY_RATIO = 0.85
DEFAULT_TOTAL_RAM_LIMIT_RATIO = 0.75

STATUS_OK = "OK"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_MEMOUT = "MEMOUT"
STATUS_ERROR = "ERROR"

CSV_FIELDNAMES = [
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


# ---------------------------------------------------------------------------
# Instance Generation & Verification
# ---------------------------------------------------------------------------

def generate(n: int, level: str, seed: int) -> tuple[list[int], list[int], int]:
    """Generate a reproducible 0/1 Knapsack instance for the given level and seed."""
    random.seed(seed)
    weights: list[int] = []
    values: list[int] = []

    if level == "easy":
        max_weight = 50
        ratio = 0.5
        for _ in range(n):
            weights.append(random.randint(1, max_weight))
            values.append(random.randint(1, 100))
    elif level == "medium":
        ratio = 0.3
        for _ in range(n):
            weight = random.randint(1, 1000)
            weights.append(weight)
            values.append(weight + random.randint(0, 100))
    elif level == "hard":
        ratio = 0.5
        for _ in range(n):
            weight = random.randint(10000, 1000000)
            weights.append(weight)
            values.append(weight + 1000)
    else:
        raise ValueError("Choose easy, medium, or hard")

    capacity = int(ratio * sum(weights))
    return weights, values, capacity


def verify(weights: list[int], values: list[int], capacity: int, result: tuple[int, list[int]]) -> bool:
    """Verify feasibility and value consistency of a knapsack solution."""
    best_value, chosen_items = result
    total_weight = 0
    total_value = 0

    for i in chosen_items:
        total_weight += weights[i]
        total_value += values[i]

    return total_weight <= capacity and total_value == best_value


# ---------------------------------------------------------------------------
# Knapsack Algorithms (Exact Mathematical Logic Preserved)
# ---------------------------------------------------------------------------

def brute_force(weights: list[int], values: list[int], capacity: int) -> tuple[int, list[int]]:
    n = len(weights)
    best_value = 0
    best_items: list[int] = []

    for number in range(2**n):
        total_weight = 0
        total_value = 0
        chosen: list[int] = []

        for i in range(n):
            if number & (1 << i):
                total_weight += weights[i]
                total_value += values[i]
                chosen.append(i)

        if total_weight <= capacity and total_value > best_value:
            best_value = total_value
            best_items = chosen

    return best_value, best_items


def backtracking(weights: list[int], values: list[int], capacity: int) -> tuple[int, list[int]]:
    best_value = 0
    best_items: list[int] = []
    chosen: list[int] = []

    def search(i: int, weight: int, value: int) -> None:
        nonlocal best_value, best_items

        if weight > capacity:
            return

        if i == len(weights):
            if value > best_value:
                best_value = value
                best_items = chosen.copy()
            return

        search(i + 1, weight, value)

        chosen.append(i)
        search(i + 1, weight + weights[i], value + values[i])
        chosen.pop()

    search(0, 0, 0)
    return best_value, best_items


def divide_and_conquer(weights: list[int], values: list[int], capacity: int) -> tuple[int, list[int]]:
    middle = len(weights) // 2

    def make_subsets(start: int, end: int) -> list[tuple[int, int, list[int]]]:
        subsets: list[tuple[int, int, list[int]]] = [(0, 0, [])]

        for i in range(start, end):
            new_subsets: list[tuple[int, int, list[int]]] = []
            for weight, value, items in subsets:
                new_weight = weight + weights[i]
                new_value = value + values[i]
                if new_weight <= capacity:
                    new_subsets.append((new_weight, new_value, items + [i]))
            subsets += new_subsets

        return subsets

    left = make_subsets(0, middle)
    right = make_subsets(middle, len(weights))
    right.sort(key=lambda item: item[0])

    useful: list[tuple[int, int, list[int]]] = []
    best = -1
    for weight, value, items in right:
        if value > best:
            useful.append((weight, value, items))
            best = value

    right_weights = [item[0] for item in useful]
    best_value = 0
    best_items: list[int] = []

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


def greedy(weights: list[int], values: list[int], capacity: int) -> tuple[int, list[int]]:
    order = list(range(len(weights)))

    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            ratio_i = values[order[i]] / weights[order[i]]
            ratio_j = values[order[j]] / weights[order[j]]
            if ratio_j > ratio_i:
                order[i], order[j] = order[j], order[i]

    total_weight = 0
    total_value = 0
    chosen: list[int] = []

    for i in order:
        if total_weight + weights[i] <= capacity:
            chosen.append(i)
            total_weight += weights[i]
            total_value += values[i]

    best_item = -1
    for i in range(len(weights)):
        if weights[i] <= capacity:
            if best_item == -1 or values[i] > values[best_item]:
                best_item = i

    if best_item != -1 and values[best_item] > total_value:
        return values[best_item], [best_item]

    return total_value, chosen


def dynamic_programming(weights: list[int], values: list[int], capacity: int) -> tuple[int, list[int]]:
    dp = [0] * (capacity + 1)

    for i in range(len(weights)):
        for c in range(capacity, weights[i] - 1, -1):
            new_value = dp[c - weights[i]] + values[i]
            if new_value > dp[c]:
                dp[c] = new_value

    return dp[capacity], []


def dynamic_programming_items(
    weights: list[int], values: list[int], capacity: int
) -> tuple[int, list[int]]:
    n = len(weights)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]
            if weights[i - 1] <= c:
                value = dp[i - 1][c - weights[i - 1]] + values[i - 1]
                if value > dp[i][c]:
                    dp[i][c] = value

    chosen: list[int] = []
    c = capacity
    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(i - 1)
            c -= weights[i - 1]

    chosen.reverse()
    return dp[n][capacity], chosen


ALGORITHMS: dict[str, Callable[[list[int], list[int], int], tuple[int, list[int]]]] = {
    "brute_force": brute_force,
    "backtracking": backtracking,
    "divide_conquer": divide_and_conquer,
    "greedy": greedy,
    "dynamic_prog": dynamic_programming_items,
}

EXACT_ALGORITHMS = (
    "dynamic_prog",
    "divide_conquer",
    "backtracking",
    "brute_force",
)


# ---------------------------------------------------------------------------
# Experimental Protocol Implementation
# ---------------------------------------------------------------------------

@dataclass
class ExperimentResult:
    """Structured record for a single algorithm execution."""

    algorithm: str
    level: str
    n: int
    seed: int
    W: int
    best_value: int | None
    time: float | None
    peak_memory: float | None
    status: str
    optimality_gap: float | None = None
    execution_note: str = ""
    chosen_items: list[int] | None = None
    valid: bool | None = None
    repetitions: int = 0

    def to_csv_row(self) -> dict[str, Any]:
        return {
            "algorithm": self.algorithm,
            "level": self.level,
            "n": self.n,
            "seed": self.seed,
            "W": self.W,
            "best_value": "" if self.best_value is None else self.best_value,
            "time": "" if self.time is None else f"{self.time:.9g}",
            "peak_memory": "" if self.peak_memory is None else round(self.peak_memory, 4),
            "status": self.status,
            "optimality_gap": "" if self.optimality_gap is None else round(self.optimality_gap, 6),
            "execution_note": self.execution_note,
        }


def _get_cpu_model() -> str:
    system = platform.system()
    if system == "Windows":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            )
            value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
            winreg.CloseKey(key)
            if value and str(value).strip():
                return str(value).strip()
        except OSError:
            pass
    elif system == "Linux":
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("model name"):
                        _, model = line.split(":", 1)
                        if model.strip():
                            return model.strip()
        except OSError:
            pass
    elif system == "Darwin":
        try:
            out = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out:
                return out
        except (OSError, subprocess.SubprocessError):
            pass
    return platform.processor() or "Unknown CPU"


def _detect_cpp_compiler() -> str:
    for compiler in ("g++", "clang++", "cl"):
        path = shutil.which(compiler)
        if path:
            try:
                flag = "/?" if compiler == "cl" else "--version"
                proc = subprocess.run([path, flag], capture_output=True, text=True, timeout=3, check=False)
                first_line = (proc.stdout or proc.stderr or "").splitlines()[0].strip()
                if first_line:
                    return f"{compiler}: {first_line} (not used; project is pure Python)"
            except (OSError, subprocess.SubprocessError, IndexError):
                return f"{compiler} at {path} (not used; project is pure Python)"
    return f"N/A (pure Python; CPython built with {platform.python_compiler()})"


def collect_environment_info() -> dict[str, Any]:
    vm = psutil.virtual_memory()
    return {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(),
        "cpu_model": _get_cpu_model(),
        "cpu_physical_cores": psutil.cpu_count(logical=False),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
        "total_ram_bytes": vm.total,
        "total_ram_gb": round(vm.total / (1024**3), 2),
        "available_ram_bytes": vm.available,
        "available_ram_gb": round(vm.available / (1024**3), 2),
        "os_name": platform.system(),
        "os_release": platform.release(),
        "os_version": platform.version(),
        "os_platform": platform.platform(),
        "architecture": platform.machine(),
        "language": "Python",
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "compiler": _detect_cpp_compiler(),
    }


def save_environment_report(
    env_info: dict[str, Any],
    json_path: str | Path | None = None,
    markdown_path: str | Path | None = None,
) -> None:
    if json_path is not None:
        json_file = Path(json_path)
        json_file.parent.mkdir(parents=True, exist_ok=True)
        json_file.write_text(json.dumps(env_info, indent=2), encoding="utf-8")

    if markdown_path is not None:
        md_file = Path(markdown_path)
        md_file.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Hardware and Software Environment Report",
            "",
            f"- **Timestamp**: {env_info['timestamp']}",
            f"- **CPU Model**: {env_info['cpu_model']}",
            f"- **CPU Cores**: {env_info['cpu_physical_cores']} physical / {env_info['cpu_logical_cores']} logical",
            f"- **Total RAM**: {env_info['total_ram_gb']} GiB ({env_info['total_ram_bytes']:,} bytes)",
            f"- **Available RAM at Start**: {env_info['available_ram_gb']} GiB ({env_info['available_ram_bytes']:,} bytes)",
            f"- **Operating System**: {env_info['os_platform']}",
            f"- **OS Version**: {env_info['os_name']} {env_info['os_release']} ({env_info['os_version']})",
            f"- **Architecture**: {env_info['architecture']}",
            f"- **Programming Language**: {env_info['language']} {env_info['python_version']} ({env_info['python_implementation']})",
            f"- **Compiler**: {env_info['compiler']}",
            "",
        ]
        md_file.write_text("\n".join(lines), encoding="utf-8")


def estimate_dp_memory_bytes(n: int, capacity: int, two_dimensional: bool = True) -> int:
    ptr_size = struct.calcsize("P")
    list_header = sys.getsizeof([])
    int_size = sys.getsizeof(10**6)
    cols = capacity + 1

    if two_dimensional:
        rows = n + 1
        row_bytes = list_header + cols * ptr_size
        table_bytes = list_header + rows * (ptr_size + row_bytes)
        int_objects_bytes = rows * cols * int_size
        return table_bytes + int_objects_bytes

    table_bytes = list_header + cols * ptr_size
    int_objects_bytes = cols * int_size
    return table_bytes + int_objects_bytes


def check_dp_memory_guard(
    n: int,
    capacity: int,
    memory_limit_bytes: int | None = None,
    two_dimensional: bool = True,
) -> tuple[bool, int, int, str]:
    estimated_bytes = estimate_dp_memory_bytes(n, capacity, two_dimensional=two_dimensional)
    vm = psutil.virtual_memory()
    safe_available = int(vm.available * AVAILABLE_RAM_SAFETY_RATIO)
    configured_limit = (
        memory_limit_bytes
        if memory_limit_bytes is not None
        else int(vm.total * DEFAULT_TOTAL_RAM_LIMIT_RATIO)
    )
    effective_limit = min(configured_limit, safe_available)

    if estimated_bytes > effective_limit:
        est_mb = estimated_bytes / (1024**2)
        cfg_mb = configured_limit / (1024**2)
        avail_mb = safe_available / (1024**2)
        reason = (
            f"MEMOUT guard: estimated DP table {est_mb:.2f} MiB exceeds safe limit "
            f"(configured={cfg_mb:.2f} MiB, available_safe={avail_mb:.2f} MiB)"
        )
        return False, estimated_bytes, effective_limit, reason

    return True, estimated_bytes, effective_limit, ""


def _get_process_peak_memory_bytes() -> int:
    proc = psutil.Process(os.getpid())
    mem_info = proc.memory_info()
    peak_wset = getattr(mem_info, "peak_wset", None)
    if peak_wset is not None and peak_wset > 0:
        return int(peak_wset)

    try:
        import resource

        ru_maxrss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        factor = 1 if platform.system() == "Darwin" else 1024
        if ru_maxrss > 0:
            return int(ru_maxrss * factor)
    except ImportError:
        pass

    return int(mem_info.rss)


def _worker_execute(
    algorithm_name: str,
    weights: list[int],
    values: list[int],
    capacity: int,
    timeout_seconds: float | None,
    repetitions: int,
    conn: Any,
) -> None:
    try:
        algorithm_fn = ALGORITHMS[algorithm_name]
        worker_start = time.perf_counter()

        t0 = time.perf_counter()
        result = algorithm_fn(weights, values, capacity)
        first_elapsed = time.perf_counter() - t0
        times = [first_elapsed]

        if first_elapsed < SHORT_RUN_THRESHOLD_SECONDS and repetitions > 1:
            for _ in range(repetitions - 1):
                if timeout_seconds is not None:
                    elapsed_total = time.perf_counter() - worker_start
                    if elapsed_total + first_elapsed >= timeout_seconds * 0.9:
                        break
                t_rep = time.perf_counter()
                result = algorithm_fn(weights, values, capacity)
                times.append(time.perf_counter() - t_rep)

        measured_time = statistics.median(times) if len(times) > 1 else times[0]
        peak_bytes = _get_process_peak_memory_bytes()
        best_value, chosen_items = result
        is_valid = verify(weights, values, capacity, result)

        note = (
            f"median of {len(times)} repetitions (< {SHORT_RUN_THRESHOLD_SECONDS:.0f}s)"
            if len(times) > 1
            else "single run (>= 1s)"
        )

        if not is_valid:
            conn.send(
                {
                    "status": STATUS_ERROR,
                    "best_value": None,
                    "chosen_items": None,
                    "time": None,
                    "peak_memory": peak_bytes / (1024**2),
                    "valid": False,
                    "repetitions": len(times),
                    "execution_note": f"verification failed ({note})",
                }
            )
            return

        conn.send(
            {
                "status": STATUS_OK,
                "best_value": int(best_value),
                "chosen_items": list(chosen_items),
                "time": float(measured_time),
                "peak_memory": peak_bytes / (1024**2),
                "valid": True,
                "repetitions": len(times),
                "execution_note": note,
            }
        )
    except (MemoryError, OverflowError) as exc:
        conn.send(
            {
                "status": STATUS_MEMOUT,
                "best_value": None,
                "chosen_items": None,
                "time": None,
                "peak_memory": None,
                "valid": None,
                "repetitions": 0,
                "execution_note": f"{type(exc).__name__}: {exc}",
            }
        )
    except Exception as exc:  # noqa: BLE001
        conn.send(
            {
                "status": STATUS_ERROR,
                "best_value": None,
                "chosen_items": None,
                "time": None,
                "peak_memory": None,
                "valid": None,
                "repetitions": 0,
                "execution_note": f"{type(exc).__name__}: {exc}",
            }
        )
    finally:
        conn.close()


def _terminate_process(process: multiprocessing.Process) -> None:
    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
    if process.is_alive():
        process.kill()
        process.join(timeout=5)


def run_with_protocol(
    algorithm_name: str,
    weights: list[int],
    values: list[int],
    capacity: int,
    level: str,
    n: int,
    seed: int,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    memory_limit_bytes: int | None = None,
    repetitions: int = DEFAULT_SHORT_RUN_REPETITIONS,
) -> ExperimentResult:
    if algorithm_name not in ALGORITHMS:
        raise ValueError(f"Unknown algorithm: {algorithm_name}")
    if repetitions < 5:
        raise ValueError("repetitions must be at least 5 per protocol requirements")

    if algorithm_name == "dynamic_prog":
        is_safe, _, _, reason = check_dp_memory_guard(
            n=len(weights),
            capacity=capacity,
            memory_limit_bytes=memory_limit_bytes,
            two_dimensional=True,
        )
        if not is_safe:
            return ExperimentResult(
                algorithm=algorithm_name,
                level=level,
                n=n,
                seed=seed,
                W=capacity,
                best_value=None,
                time=None,
                peak_memory=None,
                status=STATUS_MEMOUT,
                execution_note=reason,
            )

    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    process = ctx.Process(
        target=_worker_execute,
        args=(
            algorithm_name,
            weights,
            values,
            capacity,
            timeout_seconds,
            repetitions,
            child_conn,
        ),
    )
    process.start()
    child_conn.close()

    try:
        if parent_conn.poll(timeout_seconds):
            try:
                payload = parent_conn.recv()
            except (EOFError, BrokenPipeError):
                _terminate_process(process)
                return ExperimentResult(
                    algorithm=algorithm_name,
                    level=level,
                    n=n,
                    seed=seed,
                    W=capacity,
                    best_value=None,
                    time=None,
                    peak_memory=None,
                    status=STATUS_ERROR,
                    execution_note=f"worker exited unexpectedly (exitcode={process.exitcode})",
                )
            finally:
                parent_conn.close()

            process.join(timeout=5)
            _terminate_process(process)
            return ExperimentResult(
                algorithm=algorithm_name,
                level=level,
                n=n,
                seed=seed,
                W=capacity,
                best_value=payload["best_value"],
                time=payload["time"],
                peak_memory=payload["peak_memory"],
                status=payload["status"],
                execution_note=payload["execution_note"],
                chosen_items=payload["chosen_items"],
                valid=payload["valid"],
                repetitions=payload["repetitions"],
            )

        parent_conn.close()
        _terminate_process(process)
        return ExperimentResult(
            algorithm=algorithm_name,
            level=level,
            n=n,
            seed=seed,
            W=capacity,
            best_value=None,
            time=None,
            peak_memory=None,
            status=STATUS_TIMEOUT,
            execution_note=f"exceeded timeout limit ({timeout_seconds}s)",
        )
    except Exception as exc:  # noqa: BLE001
        parent_conn.close()
        _terminate_process(process)
        return ExperimentResult(
            algorithm=algorithm_name,
            level=level,
            n=n,
            seed=seed,
            W=capacity,
            best_value=None,
            time=None,
            peak_memory=None,
            status=STATUS_ERROR,
            execution_note=f"runner exception: {type(exc).__name__}: {exc}",
        )


def compute_optimality_gap(opt_value: int | None, greedy_value: int | None) -> float | None:
    if opt_value is None or greedy_value is None:
        return None
    if opt_value == 0:
        return 0.0 if greedy_value == 0 else None
    return ((opt_value - greedy_value) / opt_value) * 100.0


def load_existing_opt_map(csv_path: str | Path) -> dict[tuple[str, int, int, int], int]:
    path = Path(csv_path)
    if not path.exists() or path.stat().st_size == 0:
        return {}

    candidates: dict[tuple[str, int, int, int], dict[str, int]] = {}
    with path.open("r", newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            algo = row.get("algorithm", "")
            status = row.get("status", "")
            best_raw = row.get("best_value", "")
            if algo not in EXACT_ALGORITHMS or status != STATUS_OK or best_raw == "":
                continue
            try:
                key = (str(row["level"]), int(row["n"]), int(row["seed"]), int(row["W"]))
                val = int(best_raw)
            except (KeyError, ValueError):
                continue
            candidates.setdefault(key, {})[algo] = val

    opt_map: dict[tuple[str, int, int, int], int] = {}
    for key, algo_vals in candidates.items():
        for algo in EXACT_ALGORITHMS:
            if algo in algo_vals:
                opt_map[key] = algo_vals[algo]
                break
    return opt_map


def append_results_to_csv(csv_path: str | Path, results: list[ExperimentResult]) -> None:
    if not results:
        return

    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = path.exists() and path.stat().st_size > 0

    if file_exists:
        with path.open("r", newline="", encoding="utf-8") as fh:
            existing_header = next(csv.reader(fh), None)
        if existing_header is not None and existing_header != CSV_FIELDNAMES:
            raise ValueError(
                f"Existing CSV header {existing_header} does not match expected {CSV_FIELDNAMES}"
            )

    with path.open("a", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDNAMES)
        if not file_exists:
            writer.writeheader()
        for item in results:
            writer.writerow(item.to_csv_row())


def _select_opt_from_batch(batch: list[ExperimentResult]) -> int | None:
    by_algo = {
        r.algorithm: r.best_value
        for r in batch
        if r.algorithm in EXACT_ALGORITHMS and r.status == STATUS_OK and r.best_value is not None
    }
    for algo in EXACT_ALGORITHMS:
        if algo in by_algo:
            return by_algo[algo]
    return None


def _order_algorithms_exact_first(algorithm_names: list[str]) -> list[str]:
    exact = [a for a in algorithm_names if a != "greedy"]
    non_exact = [a for a in algorithm_names if a == "greedy"]
    return exact + non_exact


def run_experiments(
    algorithms: list[str],
    levels: list[str],
    n_values: list[int],
    seeds: list[int],
    csv_path: str | Path,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
    memory_limit_bytes: int | None = None,
    repetitions: int = DEFAULT_SHORT_RUN_REPETITIONS,
    env_json_path: str | Path | None = None,
    env_md_path: str | Path | None = None,
) -> list[ExperimentResult]:
    for algo in algorithms:
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algo}")

    env_info = collect_environment_info()
    save_environment_report(env_info, json_path=env_json_path, markdown_path=env_md_path)

    known_opt = load_existing_opt_map(csv_path)
    ordered_algos = _order_algorithms_exact_first(algorithms)
    sorted_n = sorted(set(n_values))
    all_results: list[ExperimentResult] = []
    timeout_n_by_algo_level: dict[tuple[str, str], int] = {}

    for level in levels:
        for n in sorted_n:
            for seed in seeds:
                weights, values, capacity = generate(n, level, seed)
                instance_key = (level, n, seed, capacity)
                batch_results: list[ExperimentResult] = []

                for algo in ordered_algos:
                    algo_level = (algo, level)
                    timed_out_n = timeout_n_by_algo_level.get(algo_level)
                    if timed_out_n is not None and n > timed_out_n:
                        result = ExperimentResult(
                            algorithm=algo,
                            level=level,
                            n=n,
                            seed=seed,
                            W=capacity,
                            best_value=None,
                            time=None,
                            peak_memory=None,
                            status=STATUS_TIMEOUT,
                            execution_note=(
                                f"skipped due to previous TIMEOUT at n={timed_out_n} (level={level})"
                            ),
                        )
                    else:
                        result = run_with_protocol(
                            algorithm_name=algo,
                            weights=weights,
                            values=values,
                            capacity=capacity,
                            level=level,
                            n=n,
                            seed=seed,
                            timeout_seconds=timeout_seconds,
                            memory_limit_bytes=memory_limit_bytes,
                            repetitions=repetitions,
                        )
                        if result.status == STATUS_TIMEOUT and timed_out_n is None:
                            timeout_n_by_algo_level[algo_level] = n

                    batch_results.append(result)

                opt_value = _select_opt_from_batch(batch_results)
                if opt_value is None:
                    opt_value = known_opt.get(instance_key)
                else:
                    known_opt[instance_key] = opt_value

                for res in batch_results:
                    if res.algorithm == "greedy" and res.status == STATUS_OK:
                        res.optimality_gap = compute_optimality_gap(opt_value, res.best_value)
                        if opt_value is None:
                            gap_note = "OPT unavailable for optimality gap"
                            res.execution_note = (
                                f"{res.execution_note}; {gap_note}"
                                if res.execution_note
                                else gap_note
                            )

                append_results_to_csv(csv_path, batch_results)
                all_results.extend(batch_results)

    return all_results


# ---------------------------------------------------------------------------
# CLI Entry Point (main)
# ---------------------------------------------------------------------------

def _print_phase_breakdown(
    gen_time: float,
    exec_time: float,
    verify_output_time: float,
    total_time: float,
) -> None:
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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="0/1 Knapsack solver and experimental protocol runner."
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
    parser.add_argument("--memory-limit-mb", type=float, default=None)
    parser.add_argument("--repetitions", type=int, default=DEFAULT_SHORT_RUN_REPETITIONS)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--env-report", default=None)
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
    )
    parser.add_argument("--n-values", nargs="+", type=int, default=[10, 15, 20, 25, 30, 35, 50, 100])
    parser.add_argument("--seeds", nargs="+", type=int, default=[1, 2, 3])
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
        save_environment_report(collect_environment_info(), markdown_path=args.env_report)

    t_gen_start = time.perf_counter()
    weights, values, capacity = generate(args.n, args.level, args.seed)
    gen_time = time.perf_counter() - t_gen_start

    names = list(ALGORITHMS.keys()) if args.algorithm == "all" else [args.algorithm]

    t_exec_start = time.perf_counter()
    results: list[ExperimentResult] = []
    for name in names:
        if name not in ALGORITHMS:
            print("Unknown algorithm:", name)
            continue
        results.append(
            run_with_protocol(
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
        )
    exec_time = time.perf_counter() - t_exec_start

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
        opt_value = load_existing_opt_map(args.csv).get((args.level, args.n, args.seed, capacity))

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
        print("Elapsed time:", f"{round(res.time, 6)} seconds" if res.time is not None else "N/A")
        print("Peak memory:", f"{round(res.peak_memory, 4)} MiB" if res.peak_memory is not None else "N/A")
        if res.algorithm == "greedy":
            print(
                "Optimality gap:",
                f"{round(res.optimality_gap, 6)}%" if res.optimality_gap is not None else "N/A",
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
