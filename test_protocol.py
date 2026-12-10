"""Validation test suite for the Knapsack experimental protocol."""

from __future__ import annotations

import csv
import tempfile
import time
import unittest
from pathlib import Path

from experiment_protocol import (
    CSV_FIELDNAMES,
    DEFAULT_TIMEOUT_SECONDS,
    STATUS_MEMOUT,
    STATUS_OK,
    STATUS_TIMEOUT,
    collect_environment_info,
    compute_optimality_gap,
    estimate_dp_memory_bytes,
    run_experiments,
    run_with_protocol,
)
from instance_generator import generate


class ExperimentalProtocolTests(unittest.TestCase):
    def test_official_timeout_constant_is_1800_seconds(self) -> None:
        self.assertEqual(DEFAULT_TIMEOUT_SECONDS, 1800)

    def test_environment_info_collection(self) -> None:
        info = collect_environment_info()
        self.assertTrue(info["cpu_model"])
        self.assertGreater(info["total_ram_bytes"], 0)
        self.assertTrue(info["os_name"])
        self.assertTrue(info["python_version"])
        self.assertTrue(info["compiler"])

    def test_small_instance_success_and_median_repetitions(self) -> None:
        weights, values, capacity = generate(10, "easy", 1)
        for algo in ("brute_force", "backtracking", "divide_conquer", "greedy", "dynamic_prog"):
            res = run_with_protocol(
                algorithm_name=algo,
                weights=weights,
                values=values,
                capacity=capacity,
                level="easy",
                n=10,
                seed=1,
            )
            self.assertEqual(res.status, STATUS_OK, msg=f"{algo} failed: {res.execution_note}")
            self.assertTrue(res.valid)
            self.assertIsNotNone(res.best_value)
            self.assertIsNotNone(res.time)
            self.assertGreater(res.time, 0.0)
            self.assertIsNotNone(res.peak_memory)
            self.assertGreater(res.peak_memory, 0.0)
            self.assertEqual(res.repetitions, 5)
            self.assertIn("median of 5 repetitions", res.execution_note)

    def test_memory_guard_triggers_memout_on_large_dp(self) -> None:
        # Large hard instance: capacity ~ 50_000_000 -> DP table >> available RAM.
        weights, values, capacity = generate(200, "hard", 1)
        estimated = estimate_dp_memory_bytes(len(weights), capacity, two_dimensional=True)
        self.assertGreater(estimated, 1024**3)

        t0 = time.perf_counter()
        res = run_with_protocol(
            algorithm_name="dynamic_prog",
            weights=weights,
            values=values,
            capacity=capacity,
            level="hard",
            n=200,
            seed=1,
        )
        guard_elapsed = time.perf_counter() - t0

        self.assertEqual(res.status, STATUS_MEMOUT)
        self.assertIsNone(res.best_value)
        self.assertIsNone(res.time)
        self.assertIsNone(res.peak_memory)
        self.assertIn("MEMOUT guard", res.execution_note)
        # Guard must skip allocation immediately without waiting/crashing.
        self.assertLess(guard_elapsed, 1.0)

    def test_memory_guard_configured_limit(self) -> None:
        weights, values, capacity = generate(50, "medium", 1)
        # Set tiny 1 MiB limit to verify configured limit enforcement.
        res = run_with_protocol(
            algorithm_name="dynamic_prog",
            weights=weights,
            values=values,
            capacity=capacity,
            level="medium",
            n=50,
            seed=1,
            memory_limit_bytes=1 * 1024 * 1024,
        )
        self.assertEqual(res.status, STATUS_MEMOUT)
        self.assertIn("MEMOUT guard", res.execution_note)

    def test_short_timeout_terminates_process(self) -> None:
        # brute_force with n=24 does 2^24 = 16.7M iterations -> > 1s in pure Python.
        weights, values, capacity = generate(24, "easy", 1)
        t0 = time.perf_counter()
        res = run_with_protocol(
            algorithm_name="brute_force",
            weights=weights,
            values=values,
            capacity=capacity,
            level="easy",
            n=24,
            seed=1,
            timeout_seconds=0.5,
        )
        wall_elapsed = time.perf_counter() - t0

        self.assertEqual(res.status, STATUS_TIMEOUT)
        self.assertIsNone(res.best_value)
        self.assertIsNone(res.time)
        self.assertIn("exceeded timeout limit", res.execution_note)
        # Should return promptly after timeout rather than running to completion.
        self.assertLess(wall_elapsed, 4.0)

    def test_optimality_gap_calculation_and_edge_cases(self) -> None:
        self.assertAlmostEqual(compute_optimality_gap(100, 90), 10.0)
        self.assertAlmostEqual(compute_optimality_gap(100, 100), 0.0)
        self.assertAlmostEqual(compute_optimality_gap(0, 0), 0.0)
        self.assertIsNone(compute_optimality_gap(0, 5))
        self.assertIsNone(compute_optimality_gap(None, 50))
        self.assertIsNone(compute_optimality_gap(100, None))

        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "gap_results.csv"
            results = run_experiments(
                algorithms=["dynamic_prog", "greedy"],
                levels=["easy"],
                n_values=[20],
                seeds=[1, 2],
                csv_path=csv_path,
                timeout_seconds=30.0,
            )
            by_key = {(r.algorithm, r.seed): r for r in results}
            for seed in (1, 2):
                dp_res = by_key[("dynamic_prog", seed)]
                greedy_res = by_key[("greedy", seed)]
                self.assertEqual(dp_res.status, STATUS_OK)
                self.assertEqual(greedy_res.status, STATUS_OK)
                expected_gap = ((dp_res.best_value - greedy_res.best_value) / dp_res.best_value) * 100.0
                self.assertAlmostEqual(greedy_res.optimality_gap, expected_gap, places=6)

    def test_timeout_propagation_rule_and_csv_preservation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "propagation.csv"
            env_json = Path(tmp) / "env.json"
            env_md = Path(tmp) / "env.md"

            # First run: small easy instance to populate existing CSV rows.
            run_experiments(
                algorithms=["greedy"],
                levels=["easy"],
                n_values=[5],
                seeds=[1],
                csv_path=csv_path,
                timeout_seconds=10.0,
                env_json_path=env_json,
                env_md_path=env_md,
            )
            self.assertTrue(env_json.exists())
            self.assertTrue(env_md.exists())

            # Second run: brute_force + greedy on easy (n=24, 26) and medium (n=6)
            # with short timeout=0.5s.
            # brute_force should TIMEOUT at easy n=24 and skip easy n=26,
            # while greedy runs OK on all, and brute_force STILL runs OK on medium n=6!
            t0 = time.perf_counter()
            run_experiments(
                algorithms=["brute_force", "greedy"],
                levels=["easy", "medium"],
                n_values=[24, 26, 6],
                seeds=[1],
                csv_path=csv_path,
                timeout_seconds=0.5,
            )
            total_elapsed = time.perf_counter() - t0

            # If n=26 had actually run and timed out, elapsed would include another timeout;
            # skipping is instantaneous.
            self.assertLess(total_elapsed, 8.0)

            with csv_path.open("r", newline="", encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))

            # 1 row from first run + (2 algos * 2 levels * 3 n_values = 12) rows = 13 rows preserved.
            self.assertEqual(len(rows), 13)
            self.assertEqual(list(rows[0].keys()), CSV_FIELDNAMES)

            lookup = {(r["algorithm"], r["level"], int(r["n"])): r for r in rows}
            self.assertEqual(lookup[("greedy", "easy", 5)]["status"], STATUS_OK)
            self.assertEqual(lookup[("brute_force", "easy", 6)]["status"], STATUS_OK)
            self.assertEqual(lookup[("brute_force", "easy", 24)]["status"], STATUS_TIMEOUT)
            self.assertIn("exceeded timeout limit", lookup[("brute_force", "easy", 24)]["execution_note"])

            self.assertEqual(lookup[("brute_force", "easy", 26)]["status"], STATUS_TIMEOUT)
            self.assertIn("skipped due to previous TIMEOUT", lookup[("brute_force", "easy", 26)]["execution_note"])
            self.assertEqual(lookup[("brute_force", "easy", 26)]["best_value"], "")
            self.assertEqual(lookup[("brute_force", "easy", 26)]["time"], "")

            # Independent across algorithms and levels:
            self.assertEqual(lookup[("greedy", "easy", 24)]["status"], STATUS_OK)
            self.assertEqual(lookup[("greedy", "easy", 26)]["status"], STATUS_OK)
            self.assertEqual(lookup[("brute_force", "medium", 6)]["status"], STATUS_OK)
            self.assertEqual(lookup[("brute_force", "medium", 24)]["status"], STATUS_TIMEOUT)
            self.assertEqual(lookup[("brute_force", "medium", 26)]["status"], STATUS_TIMEOUT)
            self.assertIn("skipped due to previous TIMEOUT", lookup[("brute_force", "medium", 26)]["execution_note"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
