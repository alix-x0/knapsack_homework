# Experimental Results Report

- **Source CSV:** `results/experimental_results.csv` (474 raw rows; 360 unique `(algorithm, level, n, seed)` records from the complete 3-seed sweep)
- **Timeout Limit:** 1800 s (30 minutes)
- **Short-Run Timing:** Median of 5 `perf_counter()` repetitions for runs `< 1 s`; single run for `>= 1 s`

## 1. Mean Runtime Tables (Per Level)

### Level: `easy` (Mean Runtime in Seconds Across 3 Seeds)

| n | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog (2D) | Greedy |
|---:|---:|---:|---:|---:|---:|
| 10 | 0.001200 | 3.061e-04 | 2.600e-05 | 2.103e-04 | 1.210e-05 |
| 15 | 0.071647 | 0.009632 | 1.794e-04 | 5.899e-04 | 2.767e-05 |
| 20 | 2.8041 | 0.284851 | 0.001178 | 0.001050 | 4.543e-05 |
| 25 | 116.83 | 9.9808 | 0.008826 | 0.001900 | 6.930e-05 |
| 30 | TIMEOUT | 340.06 | 0.116924 | 0.003690 | 1.158e-04 |
| 35 | TIMEOUT | TIMEOUT | 0.586920 | 0.003381 | 1.008e-04 |
| 50 | TIMEOUT | TIMEOUT | 889.36 | 0.007742 | 2.655e-04 |
| 100 | TIMEOUT | TIMEOUT | TIMEOUT | 0.057876 | 0.001299 |

### Level: `medium` (Mean Runtime in Seconds Across 3 Seeds)

| n | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog (2D) | Greedy |
|---:|---:|---:|---:|---:|---:|
| 10 | 0.002311 | 3.091e-04 | 3.330e-05 | 0.003957 | 2.130e-05 |
| 15 | 0.082723 | 0.003132 | 1.571e-04 | 0.007770 | 2.917e-05 |
| 20 | 3.1557 | 0.059812 | 9.738e-04 | 0.013835 | 4.667e-05 |
| 25 | 105.77 | 1.0965 | 0.005881 | 0.020293 | 5.950e-05 |
| 30 | TIMEOUT | 21.6837 | 0.045620 | 0.029431 | 7.883e-05 |
| 35 | TIMEOUT | 492.27 | 0.449890 | 0.043543 | 1.092e-04 |
| 50 | TIMEOUT | TIMEOUT | 435.47 | 0.100300 | 2.399e-04 |
| 100 | TIMEOUT | TIMEOUT | TIMEOUT | 0.469481 | 0.001014 |

### Level: `hard` (Mean Runtime in Seconds Across 3 Seeds)

| n | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog (2D) | Greedy |
|---:|---:|---:|---:|---:|---:|
| 10 | 0.001388 | 3.974e-04 | 3.857e-05 | 7.5836 | 1.517e-05 |
| 15 | 0.090671 | 0.014847 | 3.907e-04 | 15.9947 | 3.020e-05 |
| 20 | 3.0335 | 0.283320 | 0.001607 | 24.6358 | 4.327e-05 |
| 25 | 112.56 | 9.6646 | 0.012579 | 41.7236 | 6.783e-05 |
| 30 | TIMEOUT | 288.25 | 0.103304 | MEMOUT | 1.236e-04 |
| 35 | TIMEOUT | TIMEOUT | 0.869639 | MEMOUT | 1.240e-04 |
| 50 | TIMEOUT | TIMEOUT | 799.90 | MEMOUT | 2.535e-04 |
| 100 | TIMEOUT | TIMEOUT | TIMEOUT | MEMOUT | 0.001031 |

## 2. Generated Plots

- Combined runtime vs $n$ (log-scale y-axis): `results/plots/runtime_vs_n_all_levels.png`
- Runtime vs $n$ (easy, log-scale y-axis): `results/plots/runtime_vs_n_easy.png`
- Runtime vs $n$ (medium, log-scale y-axis): `results/plots/runtime_vs_n_medium.png`
- Runtime vs $n$ (hard, log-scale y-axis): `results/plots/runtime_vs_n_hard.png`
- DP runtime vs $W$ at fixed $n$ ($n \in \{10, 15, 20, 25\}$, log-scale axes): `results/plots/dp_runtime_vs_W_fixed_n.png`
- Greedy optimality gap (%) vs $n$ per level: `results/plots/greedy_gap_vs_n_by_level.png`

## 3. Largest $n$ Solved Within 30 Minutes (Exact Algorithms)

| Algorithm | `easy` | `medium` | `hard` | Notes |
|---|---:|---:|---:|---|
| Brute Force | 25 | 25 | 25 | Exceeds 1800s at n=30 on all levels |
| Backtracking | 30 | 35 | 30 | Exceeds 1800s at n=35 (easy/hard) and n=50 (medium) |
| Divide & Conquer | 50 | 50 | 50 | Solves n=50 (~382-900s); hits 1800s at n=100 |
| Dynamic Prog (2D) | 100 (max tested) | 100 (max tested) | 25 | Solves n=100 on easy/medium; MEMOUT on hard at n>=30 |

## 4. Verification Table (`easy` Level Exact Algorithms)

All exact algorithms that complete (`OK`) on the same `(n, seed)` instance must produce the identical optimal value.

| n | seed | W | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog | Status |
|---:|---:|---:|---:|---:|---:|---:|---|
| 10 | 1 | 144 | 386 | 386 | 386 | 386 | MATCH (386) |
| 10 | 2 | 98 | 482 | 482 | 482 | 482 | MATCH (482) |
| 10 | 3 | 147 | 431 | 431 | 431 | 431 | MATCH (431) |
| 15 | 1 | 211 | 625 | 625 | 625 | 625 | MATCH (625) |
| 15 | 2 | 162 | 656 | 656 | 656 | 656 | MATCH (656) |
| 15 | 3 | 220 | 604 | 604 | 604 | 604 | MATCH (604) |
| 20 | 1 | 250 | 855 | 855 | 855 | 855 | MATCH (855) |
| 20 | 2 | 205 | 840 | 840 | 840 | 840 | MATCH (840) |
| 20 | 3 | 294 | 806 | 806 | 806 | 806 | MATCH (806) |
| 25 | 1 | 339 | 1026 | 1026 | 1026 | 1026 | MATCH (1026) |
| 25 | 2 | 268 | 987 | 987 | 987 | 987 | MATCH (987) |
| 25 | 3 | 374 | 1052 | 1052 | 1052 | 1052 | MATCH (1052) |
| 30 | 1 | 388 | TIMEOUT | 1326 | 1326 | 1326 | MATCH (1326) |
| 30 | 2 | 328 | TIMEOUT | 1244 | 1244 | 1244 | MATCH (1244) |
| 30 | 3 | 442 | TIMEOUT | 1174 | 1174 | 1174 | MATCH (1174) |
| 35 | 1 | 469 | TIMEOUT | TIMEOUT | 1522 | 1522 | MATCH (1522) |
| 35 | 2 | 422 | TIMEOUT | TIMEOUT | 1460 | 1460 | MATCH (1460) |
| 35 | 3 | 511 | TIMEOUT | TIMEOUT | 1460 | 1460 | MATCH (1460) |
| 50 | 1 | 674 | TIMEOUT | TIMEOUT | 2249 | 2249 | MATCH (2249) |
| 50 | 2 | 647 | TIMEOUT | TIMEOUT | 2185 | 2185 | MATCH (2185) |
| 50 | 3 | 733 | TIMEOUT | TIMEOUT | 2102 | 2102 | MATCH (2102) |
| 100 | 1 | 1326 | TIMEOUT | TIMEOUT | TIMEOUT | 4262 | MATCH (4262) |
| 100 | 2 | 1239 | TIMEOUT | TIMEOUT | TIMEOUT | 4273 | MATCH (4273) |
| 100 | 3 | 1361 | TIMEOUT | TIMEOUT | TIMEOUT | 4150 | MATCH (4150) |

**Verification Result:** Checked 24 `(n, seed)` instances on `easy`; **0 mismatches** found.
