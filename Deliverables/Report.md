# 0/1 Knapsack Algorithms: Experimental Evaluation & Theoretical Study

**Environment:** `Intel64 Family 6 Model 158 Stepping 11, GenuineIntel` (4 physical / 4 logical cores) · `15.92 GiB` RAM · `Windows 10 (10.0.19045)` · `Python 3.14.3`  
**Dataset:** 375 `(algorithm, level, n, seed)` executions (`easy`: `n ∈ {10, 15, 20, 25, 30}`, `medium`: `n ∈ {35, 40, 50, 100, 200, 500}`, `hard`: `n ∈ {100, 200, 500, 1000}` × `seeds ∈ {1, 2, 3, 4, 5}` × 5 algorithms) recorded in [`results_new.csv`](results_new.csv).

---

## 1. Implementation Notes

### 1.1 Algorithms & Generator (`knapsack.py`)
All five algorithms are in `knapsack.py` and return `(best_value, chosen_items)`:
- **Brute Force (`brute_force`):** Iterates through subsets using **Gray code** (`gray = k ^ (k >> 1)`). Each step flips one bit and updates `total_weight` and `total_value` in $O(1)$ without recomputing from scratch, then builds `best_items` once at the end.
- **Backtracking (`backtracking`):** Recursive DFS that tracks running `weight` and `value`. It only prunes when `weight > capacity` and modifies `chosen` in-place (`append`/`pop`).
- **Divide & Conquer (`divide_and_conquer`):** Splits items at `n // 2`, builds feasible subsets for `left` and `right` incrementally, sorts `right` by weight, removes dominated pairs (`useful`), and uses `bisect_right` to find the best match for each left subset.
- **Dynamic Programming (`dynamic_programming` & `dynamic_programming_items`):** `dynamic_programming` uses a 1D array iterated backward from `W` down to `w_i` ($O(W)$ space), while `dynamic_programming_items` builds an $(n+1)\times(W+1)$ 2D table ($O(nW)$ space) to reconstruct `chosen`. On `medium n = 500` ($W \approx 75{,}000$), the 2D table uses `~920 MiB` peak memory, whereas the 1D array only needs `~2.7 MiB` ($n+1$ times less).
- **Greedy (`greedy` & `greedy_ratio`):** Sorts `(value / weight, index)` pairs once using `.sort(reverse=True)` ($O(n \log n)$), packs items greedily, and compares against the best single item (`max(greedy_ratio, best_single_item)`). In `results_new.csv`, `best_item` never changed the result across all 75 greedy runs (`0 / 75`).

`generate(n, level, seed)` creates reproducible instances (with `n <= 1000` checked):
- **`easy`:** $w_i \in [1, 50]$, $v_i \in [1, 100]$, $W = \lfloor 0.5 \sum w_i \rfloor$, $n \in \{10, 15, 20, 25, 30\}$.
- **`medium`:** $w_i \in [1, 1000]$, $v_i = w_i + \text{rand}(0, 100)$, $W = \lfloor 0.3 \sum w_i \rfloor$, $n \in \{35, 40, 50, 100, 200, 500\}$.
- **`hard`:** $w_i \in [10^4, 10^6]$, $v_i = w_i + 1000$, $W = \lfloor 0.5 \sum w_i \rfloor$, $n \in \{100, 200, 500, 1000\}$.

### 1.2 Experimental Protocol
1. **30-Minute Timeout (`1800 s`):** `run_one()` runs each solver in a separate `multiprocessing` (`spawn`) process. If `poll(1800)` times out, it calls `terminate()` (and `kill()` if needed) and records `TIMEOUT`.
2. **DP Memory Guard (`MEMOUT`):** Before allocating the 2D DP table, `dp_memory_ok()` estimates its size (`(n + 1) * (capacity + 1) * 36` bytes). If it exceeds $\min(0.75 \times \text{Total RAM},\; 0.85 \times \text{Available RAM})$ (or `--memory-limit-mb`), it skips allocation and records `MEMOUT`. `MemoryError` / `OverflowError` are also caught as `MEMOUT`.
3. **Timing & Memory:** `time.perf_counter()` times only the solver call. Runs under `1.0 s` are repeated 5 times and we take `statistics.median(times)`; runs `>= 1.0 s` run once. Peak memory (`MiB`) is read from `psutil.Process().memory_info().peak_wset`.
4. **Timeout Propagation:** `run_benchmark()` runs `n` in ascending order per level. Once an `(algorithm, level)` hits `TIMEOUT` at $n_t$, remaining seeds at $n_t$ and all $n > n_t$ are marked `TIMEOUT` without running. On `hard` (`n >= 100`), `--skip-timeouts` was used to mark `TIMEOUT` for `brute_force`, `backtracking`, and `divide_conquer`.
5. **Greedy Optimality Gap:** `compute_gap()` computes $\frac{OPT - \text{Greedy}}{OPT} \times 100\%$ using `dynamic_prog` (or the best available exact solver) on the same `(level, n, seed, W)`.

### 1.3 End-to-End `main()` Phase Breakdown
Running `knapsack.py` splits total runtime into **(a) instance generation**, **(b) algorithm execution**, and **(c) verification and output**:

| Phase | `easy, n = 10, seed = 1` (`all`) | `medium, n = 20, seed = 1` (`all`) | `hard, n = 100, seed = 1` (`greedy`, `dynamic_prog`) |
|---|---:|---:|---:|
| (a) Instance generation | `0.000044 s` (`0.00%`) | `0.000040 s` (`0.00%`) | `0.000065 s` (`0.03%`) |
| (b) Algorithm execution | `4.590317 s` (`100.00%`) | `2.359154 s` (`99.99%`) | `0.244677 s` (`99.95%`) |
| (c) Verification and output | `0.000117 s` (`0.00%`) | `0.000175 s` (`0.01%`) | `0.000051 s` (`0.02%`) |
| **Total end-to-end runtime** | **`4.590485 s`** | **`2.359372 s`** | **`0.244796 s`** |

**Dominant phase:** **(b) Algorithm execution** takes **`99.95%–100.00%`** of total runtime (mostly `spawn` process startup for small `n` and `hard` where DP hits `MEMOUT`, and actual solving for larger `n`).

---

## 2. Experimental Results: Tables

### 2.1 Runtime Summary per Algorithm and `n` (Mean / Min / Max in Seconds Across 5 Seeds)

#### Level: `easy`
| n | Brute Force (mean / min / max) | Backtracking (mean / min / max) | Divide & Conquer (mean / min / max) | Dynamic Prog 2D (mean / min / max) | Greedy (mean / min / max) |
|---:|---:|---:|---:|---:|---:|
| 10 | 2.12e-4 / 2.06e-4 / 2.19e-4 | 2.97e-4 / 2.52e-4 / 3.40e-4 | 3.33e-5 / 3.22e-5 / 3.56e-5 | 2.51e-4 / 1.61e-4 / 3.09e-4 | 5.30e-6 / 5.00e-6 / 5.40e-6 |
| 15 | 0.0109 / 0.00703 / 0.0254 | 0.0137 / 0.00929 / 0.0273 | 1.91e-4 / 1.70e-4 / 2.11e-4 | 5.93e-4 / 4.29e-4 / 8.54e-4 | 6.84e-6 / 6.70e-6 / 7.10e-6 |
| 20 | 0.8059 / 0.7089 / 0.8997 | 0.7940 / 0.5363 / 0.9992 | 0.00211 / 0.00126 / 0.00305 | 0.00166 / 8.60e-4 / 0.00319 | 8.66e-6 / 8.30e-6 / 8.90e-6 |
| 25 | 11.9778 / 8.1453 / 26.5991 | 9.7493 / 8.2515 / 13.1573 | 0.00961 / 0.00885 / 0.01148 | 0.00165 / 0.00142 / 0.00193 | 1.10e-5 / 9.90e-6 / 1.28e-5 |
| 30 | 282.324 / 270.862 / 295.623 | 302.861 / 279.872 / 332.849 | 0.06148 / 0.05599 / 0.06651 | 0.00251 / 0.00204 / 0.00288 | 1.19e-5 / 1.17e-5 / 1.21e-5 |

#### Level: `medium`
| n | Brute Force (mean / min / max) | Backtracking (mean / min / max) | Divide & Conquer (mean / min / max) | Dynamic Prog 2D (mean / min / max) | Greedy (mean / min / max) |
|---:|---:|---:|---:|---:|---:|
| 35 | `TIMEOUT` | 620.107 / 518.844 / 715.386 | 0.5308 / 0.3710 / 0.8706 | 0.05341 / 0.04349 / 0.05965 | 1.43e-5 / 1.40e-5 / 1.46e-5 |
| 40 | `TIMEOUT` | `TIMEOUT` | 2.4743 / 2.1615 / 2.9017 | 0.06888 / 0.05553 / 0.10156 | 1.64e-5 / 1.60e-5 / 1.73e-5 |
| 50 | `TIMEOUT` | `TIMEOUT` | 979.855 / 628.079 / 1522.27 *(3/5 OK)* | 0.09571 / 0.08451 / 0.10596 | 1.98e-5 / 1.96e-5 / 2.01e-5 |
| 100 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | 0.36639 / 0.32199 / 0.39546 | 4.46e-5 / 3.94e-5 / 5.70e-5 |
| 200 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | 1.51605 / 1.43870 / 1.60064 | 8.71e-5 / 8.49e-5 / 9.08e-5 |
| 500 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | 11.4666 / 11.0729 / 12.1296 | 2.53e-4 / 2.44e-4 / 2.79e-4 |

#### Level: `hard`
| n | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog 2D | Greedy (mean / min / max) |
|---:|---:|---:|---:|---:|---:|
| 100 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | `MEMOUT` | 5.11e-5 / 4.18e-5 / 8.62e-5 |
| 200 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | `MEMOUT` | 9.57e-5 / 8.71e-5 / 1.25e-4 |
| 500 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | `MEMOUT` | 2.54e-4 / 2.53e-4 / 2.56e-4 |
| 1000 | `TIMEOUT` | `TIMEOUT` | `TIMEOUT` | `MEMOUT` | 5.27e-4 / 5.21e-4 / 5.36e-4 |

### 2.2 Largest `n` Solved Within 30 Minutes (Exact Algorithms)

| Algorithm | `easy` | `medium` | `hard` | Limiting Bottleneck |
|---|---:|---:|---:|---|
| **Brute Force** | 30 (max tested) | `< 35` (`TIMEOUT`) | `< 100` (`TIMEOUT`) | Time (`> 1800 s` at `n = 35` medium) |
| **Backtracking** | 30 (max tested) | 35 | `< 100` (`TIMEOUT`) | Time (`> 1800 s` at `n = 40` medium) |
| **Divide & Conquer** | 30 (max tested) | 50 (3/5 seeds) | `< 100` (`TIMEOUT`) | Time (`> 1800 s` at `n = 50` seed 4; ~11 GiB RAM) |
| **Dynamic Prog (2D)** | 30 (max tested) | 500 (max tested) | `< 100` (`MEMOUT`) | Memory (`MEMOUT` on `hard` at `n >= 100`, > 85 GiB) |

### 2.3 Verification Table (`easy` Level — 0 Mismatches Across 25 Instances)

| n | seed | W | Brute Force | Backtracking | Divide & Conquer | Dynamic Prog | Status |
|---:|---:|---:|---:|---:|---:|---:|---|
| 10 | 1 | 144 | 386 | 386 | 386 | 386 | MATCH (386) |
| 10 | 2 | 98 | 482 | 482 | 482 | 482 | MATCH (482) |
| 10 | 3 | 147 | 431 | 431 | 431 | 431 | MATCH (431) |
| 10 | 4 | 85 | 353 | 353 | 353 | 353 | MATCH (353) |
| 10 | 5 | 160 | 348 | 348 | 348 | 348 | MATCH (348) |
| 15 | 1 | 211 | 625 | 625 | 625 | 625 | MATCH (625) |
| 15 | 2 | 162 | 656 | 656 | 656 | 656 | MATCH (656) |
| 15 | 3 | 220 | 604 | 604 | 604 | 604 | MATCH (604) |
| 15 | 4 | 151 | 507 | 507 | 507 | 507 | MATCH (507) |
| 15 | 5 | 212 | 551 | 551 | 551 | 551 | MATCH (551) |
| 20 | 1 | 250 | 855 | 855 | 855 | 855 | MATCH (855) |
| 20 | 2 | 205 | 840 | 840 | 840 | 840 | MATCH (840) |
| 20 | 3 | 294 | 806 | 806 | 806 | 806 | MATCH (806) |
| 20 | 4 | 203 | 783 | 783 | 783 | 783 | MATCH (783) |
| 20 | 5 | 280 | 765 | 765 | 765 | 765 | MATCH (765) |
| 25 | 1 | 339 | 1026 | 1026 | 1026 | 1026 | MATCH (1026) |
| 25 | 2 | 268 | 987 | 987 | 987 | 987 | MATCH (987) |
| 25 | 3 | 374 | 1052 | 1052 | 1052 | 1052 | MATCH (1052) |
| 25 | 4 | 259 | 932 | 932 | 932 | 932 | MATCH (932) |
| 25 | 5 | 325 | 856 | 856 | 856 | 856 | MATCH (856) |
| 30 | 1 | 388 | 1326 | 1326 | 1326 | 1326 | MATCH (1326) |
| 30 | 2 | 328 | 1244 | 1244 | 1244 | 1244 | MATCH (1244) |
| 30 | 3 | 442 | 1174 | 1174 | 1174 | 1174 | MATCH (1174) |
| 30 | 4 | 318 | 1161 | 1161 | 1161 | 1161 | MATCH (1161) |
| 30 | 5 | 395 | 1054 | 1054 | 1054 | 1054 | MATCH (1054) |

---

## 3. Experimental Figures

![Runtime vs n across all levels](plots/runtime_vs_n_all_levels.png)

![DP runtime vs W at fixed n](plots/dp_runtime_vs_W_fixed_n.png)

![Greedy optimality gap vs n per level](plots/greedy_gap_vs_n_by_level.png)

*(Individual level plots are also included in `plots/runtime_vs_n_easy.png`, `plots/runtime_vs_n_medium.png`, and `plots/runtime_vs_n_hard.png`.)*

---

## 4. Theoretical Analysis

### 4.1 Complexity Summary

| Algorithm | Time (Best Case) | Time (Worst Case) | Auxiliary Space (incl. Stack) |
|---|---|---|---|
| **Brute Force (Gray code)** | $\Theta(2^n)$ | $\Theta(2^n)$ | $O(n)$ |
| **Backtracking** | $\Theta(n)$ | $\Theta(2^n)$ | $O(n)$ (depth-$n$ stack) |
| **Divide & Conquer** | $\Omega(n)$ | $O(n \cdot 2^{n/2})$ | $O(n \cdot 2^{n/2})$ |
| **Dynamic Prog (2D)** | $\Theta(nW)$ | $\Theta(nW)$ | $\Theta(nW)$ |
| **Dynamic Prog (1D)** | $\Theta(n + W + \sum_i \max(0, W - w_i + 1))$ | $\Theta(nW)$ | $\Theta(W)$ |
| **Greedy (`greedy`)** | $\Theta(n \log n)$ | $\Theta(n \log n)$ | $\Theta(n)$ |

**Recurrence & Counting Justifications:**
1. **Brute Force (Gray code):** The loop runs $2^n - 1$ iterations, each flipping 1 bit (`diff.bit_length()`) and doing $O(1)$ arithmetic, plus one $O(n)$ scan at the end $\implies \Theta(2^n)$ in both best and worst case.
2. **Backtracking:** Recurrence $T(n) = 2T(n - 1) + O(1)$ when no branch is pruned before depth $n$, solving to $\Theta(2^n)$ worst case; if every item has $w_i > W$, the "take" branch prunes immediately at $O(1)$, leaving $T(n) = T(n-1) + O(1) \implies \Theta(n)$ best case.
3. **Divide & Conquer:** Splitting at $n/2$ generates at most $2^{\lceil n/2 \rceil}$ subsets per half with $O(n)$ list copies, sorts $R$ in $O(|R|\log|R|) = O(n \cdot 2^{n/2})$, and runs $\le 2^{\lfloor n/2 \rfloor}$ binary searches of cost $O(n)$ $\implies O(n \cdot 2^{n/2})$ worst case ($\Omega(n)$ when all items exceed $W$).
4. **Dynamic Programming:** 2D DP fills $(n + 1)(W + 1)$ cells in $O(1)$ per cell plus $O(n)$ backtracking $\implies \Theta(nW)$ best and worst case. 1D DP initializes $W+1$ entries and loops `range(W, w_i - 1, -1)` per item $\implies \Theta(nW)$ worst case and $\Theta(n + W)$ best case (when $w_i > W$ for all $i$).
5. **Greedy:** Building the `(ratio, index)` list takes $\Theta(n)$, Timsort takes $\Theta(n \log n)$, and the packing and `best_item` scans each take $\Theta(n)$ $\implies \Theta(n \log n)$ best and worst case.

### 4.2 Proof Sketches
- **(a) Divide & Conquer Correctness & Complexity:** Partitioning indices into $A=\{0,\dots,\lfloor n/2\rfloor-1\}$ and $B=\{\lfloor n/2\rfloor,\dots,n-1\}$ decomposes any feasible subset $S$ into $S_L \subseteq A$ and $S_R \subseteq B$ with $w(S_L)+w(S_R) \le W$. After sorting `right` by weight, filtering `useful` discards only dominated entries $(w', v')$ for which an earlier $(w'', v'')$ satisfies $w'' \le w'$ and $v'' \ge v'$, which cannot strictly improve any left subset. Since `useful` has non-decreasing weights and strictly increasing values, `bisect_right` locates the optimal partner for each $S_L$ in $O(\log |R|) = O(n)$ time. Generating up to $2^{\lceil n/2\rceil}$ subsets with list copies `items + [i]`, sorting, and searching each cost $O(n \cdot 2^{n/2})$.
- **(b) DP Recurrence & Correctness:** With $K(0, c) = 0$ and $K(i, c) = K(i-1, c)$ if $w_{i-1} > c$, else $\max(K(i-1, c),\; K(i-1, c-w_{i-1}) + v_{i-1})$, induction on $i$ proves optimality: any optimal subset for $(i, c)$ either excludes item $i-1$ (achieving $K(i-1, c)$) or includes it (requiring feasibility $w_{i-1} \le c$ and optimal sub-solution $K(i-1, c - w_{i-1})$ by cut-and-paste).
- **(c) Greedy Non-Optimality:**
  - *Counter-example against `greedy`:* $W = 10$, items $(2, 20), (5, 45), (5, 45)$ (ratios $10, 9, 9$). `greedy` takes $\{0, 1\} \implies 65$ (best single item $= 45$), whereas $OPT = 90$ ($\{1, 2\}$), a $27.78\%$ gap.
  - *Arbitrarily large gap:* For pure ratio-greedy on $W = M$ with $(1, 2)$ and $(M, M)$, Greedy gets $2$ while $OPT = M$, so gap $= (M-2)/M \to 100\%$ as $M \to \infty$. Because `greedy` includes a best-single-item fallback, it guarantees a $\frac{1}{2}$-approximation (gap $< 50\%$), which is tight via $W = 2M$ with $(2, 3), (M, M), (M, M)$ yielding gap $(M-3)/(2M) \to 50\%$.

### 4.3 Pseudo-Polynomial Behavior & Why `hard` Defeats DP
Because binary input encoding takes $B = \Theta(n + \sum \log_2 w_i + \sum \log_2 v_i + \log_2 W)$ bits, $W = \Theta(2^{\log_2 W})$ is exponential in the bit-length of $W$. Thus $O(nW)$ is pseudo-polynomial, not polynomial in $B$. On `hard` ($w_i \in [10^4, 10^6]$, $W \approx 2.5 \times 10^5 n$), at $n = 100$ ($W \approx 2.5 \times 10^7$) the estimated 2D DP footprint reaches $\approx 85\text{–}95\text{ GiB}$ (and up to $\approx 8.8\text{ TiB}$ at $n = 1000$), triggering `MEMOUT` before allocation on every `hard` instance.

---

## 5. Discussion: Predicted vs. Measured

| Algorithm | Theoretical Prediction | Measured Empirical Fit (`results_new.csv`) | Explanation |
|---|---|---|---|
| **Brute Force (Gray code)** | $\Theta(2^n)$ | `easy`: **$2.022^n$** | Incremental Gray-code updates remove the inner $O(n)$ loop, matching $2^n$ closely. |
| **Backtracking** | $O(2^n)$ worst / $\Theta(n)$ best | `easy`: **$1.984^n$** | Matches $2^n$ closely; pruning keeps `medium` $n = 35$ solvable in `~620 s` before timing out at $n = 40$. |
| **Divide & Conquer** | $O(n \cdot 2^{n/2})$ ($\sqrt{2} \approx 1.414^n$) | `easy`: **$1.461^n$** · `medium`: **$1.674^n$** | Close to $1.414^n$ on `easy`; steeper on `medium` (`n = 50`) due to `~11.3 GiB` RAM allocation and paging overhead. |
| **Dynamic Prog (2D)** | $\Theta(nW)$ ($nW \propto W^2$ when $W \propto n$) | Log-log slope vs $W$: **`1.962`** (`easy`), **`2.043`** (`medium`) | Since $W = \lfloor \rho \sum w_i \rfloor \propto n$, scaling $n$ and $W$ together yields $\Theta(W^2)$ growth (slope $\approx 2.0$). |
| **Greedy (`greedy`)** | $\Theta(n \log n)$ | Log-log slope vs $n$: **`1.078`** (`medium`), **`1.021`** (`hard`) | Confirms near-linear $O(n \log n)$ scaling from Timsort up to $n = 1000$ (`0.53 ms`). |

---

## 6. Conclusion: Which Algorithm to Choose per Level

1. **`easy` ($w_i \le 50$, small $W$) — Use Dynamic Programming (2D):**
   Solves all `easy` instances up to $n = 30$ in **`0.0025 s`** (`~20.3 MiB`) with exact answers, while Brute Force and Backtracking take `~280–303 s` at $n = 30$ and Greedy has up to a **`4.88%`** gap (`0.65%` mean).
2. **`medium` ($w_i \le 1000$, moderate $W$) — Use Dynamic Programming (2D) (or 1D DP / Greedy if RAM is tight):**
   Solves up to $n = 500$ in **`11.47 s`** (`~920 MiB`) while all three exponential algorithms time out (`n = 35–50`). If memory is limited, 1D DP ($O(W)$ space) keeps the exact value, and **Greedy** (`0.00025 s` at $n = 500$) is a great fast alternative (`0.60%` mean gap, `5.43%` max).
3. **`hard` ($w_i \in [10^4, 10^6]$, huge $W$) — Use Greedy for $n \ge 100$:**
   `hard` capacities ($W \approx 2.5 \times 10^7$ at $n = 100$ up to $2.5 \times 10^8$ at $n = 1000$) cause 2D DP to hit `MEMOUT` (`~85 GiB` to `8.8 TiB` estimated), and Brute Force, Backtracking, and Divide & Conquer all time out at $n \ge 100$. **Greedy** (`0.05 ms` at $n = 100$ to `0.53 ms` at $n = 1000$) is the only algorithm that runs fast at this scale.
