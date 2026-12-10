"""Experimental protocol for evaluating and comparing Knapsack algorithms."""

from __future__ import annotations

import csv
import datetime
import json
import multiprocessing
import os
import platform
import shutil
import statistics
import struct
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable

import psutil

from backtracking import backtracking
from brute_force import brute_force
from divide_conquer import divide_and_conquer
from dynamic_prog import dynamic_programming, dynamic_programming_items
from greedy import greedy
from instance_generator import generate
from verification import verify

DEFAULT_TIMEOUT_SECONDS = 1800
SHORT_RUN_THRESHOLD_SECONDS = 1.0
DEFAULT_SHORT_RUN_REPETITIONS = 5
AVAILABLE_RAM_SAFETY_RATIO = 0.85
DEFAULT_TOTAL_RAM_LIMIT_RATIO = 0.75

STATUS_OK = "OK"
STATUS_TIMEOUT = "TIMEOUT"
STATUS_MEMOUT = "MEMOUT"
STATUS_ERROR = "ERROR"

ALGORITHMS: dict[str, Callable[[list[int], list[int], int], tuple[int, list[int]]]] = {
    "brute_force": brute_force,
    "backtracking": backtracking,
    "divide_conquer": divide_and_conquer,
    "greedy": greedy,
    "dynamic_prog": dynamic_programming_items,
}

# Exact algorithms ordered by preference when determining OPT.
EXACT_ALGORITHMS = (
    "dynamic_prog",
    "divide_conquer",
    "backtracking",
    "brute_force",
)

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
        """Serialize to CSV row using empty strings for unavailable values."""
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
            "optimality_gap": (
                "" if self.optimality_gap is None else round(self.optimality_gap, 6)
            ),
            "execution_note": self.execution_note,
        }


def _get_cpu_model() -> str:
    """Retrieve a descriptive CPU model string for the current OS."""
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
    """Detect C++ compiler if installed, or report the CPython C compiler."""
    for compiler in ("g++", "clang++", "cl"):
        path = shutil.which(compiler)
        if path:
            try:
                flag = "/?" if compiler == "cl" else "--version"
                proc = subprocess.run(
                    [path, flag],
                    capture_output=True,
                    text=True,
                    timeout=3,
                    check=False,
                )
                first_line = (proc.stdout or proc.stderr or "").splitlines()[0].strip()
                if first_line:
                    return f"{compiler}: {first_line} (not used; project is pure Python)"
            except (OSError, subprocess.SubprocessError, IndexError):
                return f"{compiler} at {path} (not used; project is pure Python)"
    return f"N/A (pure Python; CPython built with {platform.python_compiler()})"


def collect_environment_info() -> dict[str, Any]:
    """Collect hardware, OS, language, and compiler metadata."""
    vm = psutil.virtual_memory()
    total_ram_gb = round(vm.total / (1024**3), 2)
    available_ram_gb = round(vm.available / (1024**3), 2)

    return {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(),
        "cpu_model": _get_cpu_model(),
        "cpu_physical_cores": psutil.cpu_count(logical=False),
        "cpu_logical_cores": psutil.cpu_count(logical=True),
        "total_ram_bytes": vm.total,
        "total_ram_gb": total_ram_gb,
        "available_ram_bytes": vm.available,
        "available_ram_gb": available_ram_gb,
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
    """Save collected hardware and software environment metadata to disk."""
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
            (
                f"- **CPU Cores**: {env_info['cpu_physical_cores']} physical / "
                f"{env_info['cpu_logical_cores']} logical"
            ),
            (
                f"- **Total RAM**: {env_info['total_ram_gb']} GiB "
                f"({env_info['total_ram_bytes']:,} bytes)"
            ),
            (
                f"- **Available RAM at Start**: {env_info['available_ram_gb']} GiB "
                f"({env_info['available_ram_bytes']:,} bytes)"
            ),
            f"- **Operating System**: {env_info['os_platform']}",
            f"- **OS Version**: {env_info['os_name']} {env_info['os_release']} ({env_info['os_version']})",
            f"- **Architecture**: {env_info['architecture']}",
            (
                f"- **Programming Language**: {env_info['language']} "
                f"{env_info['python_version']} ({env_info['python_implementation']})"
            ),
            f"- **Compiler**: {env_info['compiler']}",
            "",
        ]
        md_file.write_text("\n".join(lines), encoding="utf-8")


def estimate_dp_memory_bytes(n: int, capacity: int, two_dimensional: bool = True) -> int:
    """Estimate memory in bytes required to allocate and fill a Python DP table."""
    if n < 0 or capacity < 0:
        raise ValueError("n and capacity must be non-negative")

    ptr_size = struct.calcsize("P")
    list_header = sys.getsizeof([])
    int_size = sys.getsizeof(10**6)
    cols = capacity + 1

    if two_dimensional:
        rows = n + 1
        row_bytes = list_header + cols * ptr_size
        table_bytes = list_header + rows * (ptr_size + row_bytes)
        # Account for newly allocated Python int objects produced across cells.
        int_objects_bytes = rows * cols * int_size
        return table_bytes + int_objects_bytes

    table_bytes = list_header + cols * ptr_size
    int_objects_bytes = cols * int_size
    return table_bytes + int_objects_bytes


def get_default_memory_limit_bytes() -> int:
    """Return the default configured memory limit in bytes."""
    vm = psutil.virtual_memory()
    return int(vm.total * DEFAULT_TOTAL_RAM_LIMIT_RATIO)


def check_dp_memory_guard(
    n: int,
    capacity: int,
    memory_limit_bytes: int | None = None,
    two_dimensional: bool = True,
) -> tuple[bool, int, int, str]:
    """Check whether a DP table can be allocated safely within limits and free RAM.

    Returns:
        (is_safe, estimated_bytes, effective_limit_bytes, reason)
    """
    estimated_bytes = estimate_dp_memory_bytes(n, capacity, two_dimensional=two_dimensional)
    vm = psutil.virtual_memory()
    safe_available = int(vm.available * AVAILABLE_RAM_SAFETY_RATIO)
    configured_limit = (
        memory_limit_bytes if memory_limit_bytes is not None else get_default_memory_limit_bytes()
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
    """Read OS-tracked process peak memory without Python loop overhead."""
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
    """Subprocess worker executing one algorithm with accurate timing and memory capture."""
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

        if len(times) > 1:
            note = f"median of {len(times)} repetitions (< {SHORT_RUN_THRESHOLD_SECONDS:.0f}s)"
        else:
            note = "single run (>= 1s)"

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
    """Safely terminate a subprocess and ensure it does not remain running."""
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
    """Execute one algorithm under timeout, memory guard, and timing protocol."""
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
                    execution_note=(
                        f"worker exited unexpectedly (exitcode={process.exitcode})"
                    ),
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
    """Compute Gap(%) = ((OPT - Greedy) / OPT) * 100 safely."""
    if opt_value is None or greedy_value is None:
        return None
    if opt_value == 0:
        return 0.0 if greedy_value == 0 else None
    return ((opt_value - greedy_value) / opt_value) * 100.0


def load_existing_opt_map(csv_path: str | Path) -> dict[tuple[str, int, int, int], int]:
    """Load known OPT values from an existing CSV keyed by (level, n, seed, W)."""
    path = Path(csv_path)
    if not path.exists() or path.stat().st_size == 0:
        return {}

    candidates: dict[tuple[str, int, int, int], dict[str, int]] = {}
    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            algo = row.get("algorithm", "")
            status = row.get("status", "")
            best_raw = row.get("best_value", "")
            if algo not in EXACT_ALGORITHMS or status != STATUS_OK or best_raw == "":
                continue
            try:
                key = (
                    str(row["level"]),
                    int(row["n"]),
                    int(row["seed"]),
                    int(row["W"]),
                )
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


def load_resume_state(
    csv_path: str | Path,
) -> tuple[set[tuple[str, str, int, int]], dict[tuple[str, str], int]]:
    """Load completed (algorithm, level, n, seed) keys and prior timeout thresholds from CSV."""
    path = Path(csv_path)
    if not path.exists() or path.stat().st_size == 0:
        return set(), {}

    completed_keys: set[tuple[str, str, int, int]] = set()
    timeout_n_by_algo_level: dict[tuple[str, str], int] = {}

    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                algo = str(row["algorithm"])
                level = str(row["level"])
                n_val = int(row["n"])
                seed_val = int(row["seed"])
                status = str(row.get("status", ""))
            except (KeyError, ValueError):
                continue

            completed_keys.add((algo, level, n_val, seed_val))
            if status == STATUS_TIMEOUT:
                key = (algo, level)
                prev_n = timeout_n_by_algo_level.get(key)
                if prev_n is None or n_val < prev_n:
                    timeout_n_by_algo_level[key] = n_val

    return completed_keys, timeout_n_by_algo_level


def append_results_to_csv(csv_path: str | Path, results: list[ExperimentResult]) -> None:
    """Append ExperimentResult rows to CSV, preserving all previously collected results."""
    if not results:
        return

    path = Path(csv_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = path.exists() and path.stat().st_size > 0

    if file_exists:
        with path.open("r", newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            existing_header = next(reader, None)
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
    """Select OPT from exact algorithms that succeeded in the same instance batch."""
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
    """Keep deterministic ordering while running exact algorithms before greedy."""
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
    resume: bool = False,
) -> list[ExperimentResult]:
    """Run the full experimental sweep with timeout propagation, gap calculation, and CSV logging."""
    for algo in algorithms:
        if algo not in ALGORITHMS:
            raise ValueError(f"Unknown algorithm: {algo}")

    env_info = collect_environment_info()
    save_environment_report(env_info, json_path=env_json_path, markdown_path=env_md_path)

    known_opt = load_existing_opt_map(csv_path)
    ordered_algos = _order_algorithms_exact_first(algorithms)
    sorted_n = sorted(set(n_values))
    all_results: list[ExperimentResult] = []

    # Track smallest n that timed out per (algorithm, level) independently.
    timeout_n_by_algo_level: dict[tuple[str, str], int] = {}
    completed_keys: set[tuple[str, str, int, int]] = set()
    if resume:
        completed_keys, prior_timeouts = load_resume_state(csv_path)
        timeout_n_by_algo_level.update(prior_timeouts)

    for level in levels:
        for n in sorted_n:
            for seed in seeds:
                pending_algos = [
                    algo
                    for algo in ordered_algos
                    if not (resume and (algo, level, n, seed) in completed_keys)
                ]
                if not pending_algos:
                    continue

                weights, values, capacity = generate(n, level, seed)
                instance_key = (level, n, seed, capacity)
                batch_results: list[ExperimentResult] = []

                for algo in pending_algos:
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
                                f"skipped due to previous TIMEOUT at n={timed_out_n} "
                                f"(level={level})"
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
