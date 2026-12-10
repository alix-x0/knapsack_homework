# Theoretical Study: 0/1 Knapsack Algorithms

This document analyzes the five 0/1 Knapsack algorithms implemented in this repository—`brute_force.py`, `backtracking.py`, `divide_conquer.py`, `dynamic_prog.py`, and `greedy.py`—and compares their theoretical time/space complexity against the empirical measurements recorded in [experimental_results.csv](results/experimental_results.csv) and [results_report.md](results/results_report.md).

Let $n$ be the number of items, $w_i \in \mathbb{Z}_{>0}$ and $v_i \in \mathbb{Z}_{>0}$ be the weight and value of item $i \in \{0, \dots, n-1\}$, and $W$ be the knapsack capacity (`capacity`).

---

## 5. Time Complexity (Best and Worst Case)

| Algorithm | Implementation | Best Case | Worst Case | Justification |
|---|---|---|---|---|
| **Brute Force** | `brute_force.py` | $\Theta(n \cdot 2^n)$ | $\Theta(n \cdot 2^n)$ | Unconditional bitmask enumeration |
| **Backtracking** | `backtracking.py` | $\Theta(n)$ | $\Theta(2^n)$ | Binary decision tree with feasibility pruning |
| **Divide & Conquer** | `divide_conquer.py` | $\Omega(n \cdot 2^{n/2})$ | $O(n \cdot 2^{n/2})$ | Meet-in-the-middle (without capacity-pruning collapse) |
| **Dynamic Programming (2D)** | `dynamic_prog.py` (`dynamic_programming_items`) | $\Theta(nW)$ | $\Theta(nW)$ | Full $(n+1)\times(W+1)$ table construction and fill |
| **Dynamic Programming (1D)** | `dynamic_prog.py` (`dynamic_programming`) | $\Theta(n + W + \sum_{i} \max(0, W - w_i + 1))$ | $\Theta(nW)$ | Backward loop `range(W, w_i - 1, -1)` |
| **Greedy** | `greedy.py` | $\Theta(n^2)$ (code) / $\Theta(n \log n)$ (optimal sort) | $\Theta(n^2)$ (code) / $\Theta(n \log n)$ (optimal sort) | Nested $O(n^2)$ sort in `greedy.py` |

### Detailed Justifications

1. **Brute Force (`brute_force.py`):**
   - The outer loop `for number in range(2 ** n)` runs exactly $2^n$ times regardless of weights, values, or $W$.
   - For each subset mask, the inner loop `for i in range(n)` runs $n$ iterations checking `number & (1 << i)`.
   - Total operations: $\sum_{k=0}^{2^n - 1} n = n \cdot 2^n \in \Theta(n \cdot 2^n)$ in both best and worst case.

2. **Backtracking (`backtracking.py`):**
   - At depth $i$, `search(i, weight, value)` checks feasibility (`if weight > capacity: return`), then recursively branches on excluding item $i$ (`search(i + 1, weight, value)`) and including item $i$ (`search(i + 1, weight + weights[i], value + values[i])`).
   - **Worst case:** When $\sum_{i=0}^{n-1} w_i \le W$ (or pruning never triggers before depth $n$), the recurrence is $T(n) = 2T(n - 1) + O(1)$ with $T(0) = O(n)$ at leaves where `chosen.copy()` runs, giving:
     $$T(n) = \sum_{k=0}^{n-1} 2^k \cdot c + 2^n \cdot O(n) \text{ (if all leaves improve } \text{best\_value}\text{, though } \text{best\_value} \text{ improves at most } O(2^n) \text{ times; standard node count is } 2^{n+1}-1\text{)} \implies \Theta(2^n).$$
     (Specifically, since every leaf is reached in increasing value-sum order along at most $2^n$ leaves and `chosen.copy()` only executes when `value > best_value`, total work is $\Theta(2^n)$ nodes plus at most $O(n)$ per improvement.)
   - **Best case:** If every item individually exceeds capacity ($w_i > W$ for all $i$), the "take item $i$" branch immediately returns at depth $i+1$ in $O(1)$ time, leaving only the single "skip all" spine of length $n$: $T(n) = T(n-1) + O(1) \implies \Theta(n)$.

3. **Divide and Conquer / Meet-in-the-Middle (`divide_conquer.py`):**
   - Splits the $n$ items at `middle = n // 2` into two halves of sizes $n_L = \lfloor n/2 \rfloor$ and $n_R = \lceil n/2 \rceil$.
   - **Worst case:** When all subset sums fit within $W$, `make_subsets` generates $|L| = 2^{n_L}$ and $|R| = 2^{n_R}$ subsets. In each iteration $i$, appending `items + [i]` copies a list of length up to $O(n)$, costing:
     $$\sum_{k=0}^{n/2 - 1} O(k \cdot 2^k) = O(n \cdot 2^{n/2}).$$
     Sorting $R$ takes $O(|R| \log |R|) = O(n \cdot 2^{n/2})$. Filtering Pareto-optimal subsets in `useful` takes $O(|R|) = O(2^{n/2})$. For each of the $|L| \le 2^{n/2}$ left subsets, `bisect_right` takes $O(\log |R|) = O(n)$ and concatenating `left_items + useful[pos][2]` takes $O(n)$ when a new best is found. Total: $O(n \cdot 2^{n/2})$.
   - **Best case:** Even when items are heavy ($w_i > W$ for all $i$, so $|L|=|R|=1$), checking $n$ items gives $\Omega(n)$; for typical non-trivial instances where subsets fit ($w_i \ll W$), the cost is $\Theta(n \cdot 2^{n/2})$.

4. **Dynamic Programming (`dynamic_prog.py`):**
   - **`dynamic_programming_items` (2D, used by the experimental runner):** Allocates $(n + 1)$ rows of length $(W + 1)$ in $\Theta(nW)$ time, fills every cell `dp[i][c]` for $i \in \{1,\dots,n\}$ and $c \in \{0,\dots,W\}$ with $O(1)$ work per cell ($\Theta(nW)$), and reconstructs items in $\Theta(n)$. Total time is **$\Theta(nW)$** in both best and worst case.
   - **`dynamic_programming` (1D):** Initializes `dp` in $\Theta(W)$, then for each $i$ loops `c` from $W$ down to $w_i$ ($\max(0, W - w_i + 1)$ steps). Worst case (when $w_i \ll W$) is $\Theta(nW)$; best case (if $w_i > W$ for all $i$) is $\Theta(n + W)$.

5. **Greedy (`greedy.py`):**
   - Lines 8–14 sort `order` using an explicit double loop:
     $$\sum_{i=0}^{n-1} \sum_{j=i+1}^{n-1} O(1) = \frac{n(n-1)}{2} \in \Theta(n^2).$$
   - The greedy selection loop (`for i in order`) and the best-single-item comparison loop (`for i in range(len(weights))`) each take $\Theta(n)$.
   - Therefore, as implemented in `greedy.py`, both best and worst case time complexity are **$\Theta(n^2)$** (whereas replacing lines 8–14 with Python's built-in `sort()` would yield $\Theta(n \log n)$).

---

## 6. Space Complexity (Auxiliary Memory & Stack)

| Algorithm | Auxiliary Heap Space | Recursion Stack | Total Auxiliary Space |
|---|---|---|---|
| **Brute Force** | $O(n)$ (`chosen`, `best_items`) | $O(1)$ | **$O(n)$** |
| **Backtracking** | $O(n)$ (`chosen`, `best_items`) | $O(n)$ (max depth $n$) | **$O(n)$** |
| **Divide & Conquer** | $O(n \cdot 2^{n/2})$ (`left`, `right`, `useful` with item lists) | $O(1)$ (iterative) | **$O(n \cdot 2^{n/2})$** |
| **Dynamic Programming (2D)** | $\Theta(nW)$ (`dp` table of $(n+1)(W+1)$ cells) + $O(n)$ `chosen` | $O(1)$ | **$\Theta(nW)$** |
| **Dynamic Programming (1D)** | $\Theta(W)$ (`dp` array of size $W+1$) | $O(1)$ | **$\Theta(W)$** |
| **Greedy** | $\Theta(n)$ (`order`, `chosen`) | $O(1)$ | **$\Theta(n)$** |

*(Note: `divide_conquer.py` stores a full `items` Python `list` inside every `(weight, value, items)` tuple in `left` and `right`, making its space $O(n \cdot 2^{n/2})$ rather than $O(2^{n/2})$. In our measurements at $n = 50$, this reached **11.0–12.0 GiB** peak working set.)*

---

## 7. Proof Sketches

### (a) Divide and Conquer (Meet-in-the-Middle): Correctness and $O(n \cdot 2^{n/2})$ Complexity

**Correctness:**
1. Partition the item index set $\{0, \dots, n-1\}$ into $A = \{0, \dots, m-1\}$ and $B = \{m, \dots, n-1\}$ where $m = \lfloor n/2 \rfloor$.
2. Any feasible subset $S \subseteq \{0, \dots, n-1\}$ with $\sum_{i \in S} w_i \le W$ decomposes uniquely into $S_L = S \cap A$ and $S_R = S \cap B$, with:
   $$w(S_L) + w(S_R) \le W, \qquad v(S_L) + v(S_R) = v(S).$$
   In particular, $w(S_L) \le W$ and $w(S_R) \le W$, so `make_subsets` (which keeps every feasible subset with weight $\le W$) generates $S_L \in \text{left}$ and $S_R \in \text{right}$.
3. After sorting `right` by non-decreasing weight, consider the filtering loop producing `useful`: an entry $(w', v', \text{items}')$ is discarded only if an earlier entry $(w'', v'', \text{items}'')$ already satisfied $w'' \le w'$ and $v'' \ge v'$. Such a discarded subset $(w', v')$ is **dominated**: for any left subset with remaining capacity $R_{\text{cap}} = W - w(S_L) \ge w'$, we also have $R_{\text{cap}} \ge w''$, and choosing $v''$ yields $v(S_L) + v'' \ge v(S_L) + v'$. Thus pruning dominated entries preserves the maximum achievable value for every capacity threshold.
4. In `useful`, weights are non-decreasing and values are **strictly increasing** (`if value > best`). Therefore, for any fixed $S_L$, among all $(w_R, v_R) \in \text{useful}$ satisfying $w_R \le W - w(S_L)$, the maximum value $v_R$ occurs at the **last** (rightmost) index `position = bisect_right(right_weights, W - w(S_L)) - 1`. Taking the maximum over all $S_L \in \text{left}$ recovers the global optimum.

**Why it costs $O(n \cdot 2^{n/2})$:**
- Let $k = \lceil n/2 \rceil \le (n+1)/2$. Then $|L| \le 2^{\lfloor n/2 \rfloor} \le 2^{n/2}$ and $|R| \le 2^{\lceil n/2 \rceil} = O(2^{n/2})$.
- Generating `left` and `right` processes at most $2^{k}$ subsets and copies `items + [i]` of length $\le k \le n$, costing $O(n \cdot 2^{n/2})$.
- Sorting `right` costs $O(|R| \log |R|) = O(2^{n/2} \cdot \log(2^{n/2})) = O(n \cdot 2^{n/2})$.
- Scanning `left` performs at most $2^{n/2}$ binary searches of cost $O(\log |R|) = O(n)$ each, plus $O(n)$ list concatenation on improvements, costing $O(n \cdot 2^{n/2})$.
- Summing all phases yields $O(n \cdot 2^{n/2})$.

---

### (b) Dynamic Programming Recurrence and Correctness

Let $K(i, c)$ denote the maximum value achievable using a subset of the first $i$ items $\{0, \dots, i-1\}$ with total weight at most $c$ ($0 \le i \le n$, $0 \le c \le W$).

**Base cases:**
$$K(0, c) = 0 \quad \text{for all } 0 \le c \le W \quad (\text{empty item set}).$$

**Recurrence (for $i \ge 1$):**
$$K(i, c) = \begin{cases} K(i - 1, c) & \text{if } w_{i-1} > c, \\[6pt] \max\!\Big(K(i - 1, c),\; K(i - 1, c - w_{i-1}) + v_{i-1}\Big) & \text{if } w_{i-1} \le c. \end{cases}$$

*(Using 0-based arrays `weights[i - 1]` and `values[i - 1]` for the $i$-th item, matching `dynamic_prog.py` lines 28–34.)*

**Proof of Correctness (by induction on $i$):**
- **Base case ($i = 0$):** No items are available, so the only feasible subset is $\emptyset$ with value $0 = K(0, c)$.
- **Inductive step ($i \ge 1$):** Assume $K(i-1, c')$ is optimal for all $0 \le c' \le W$. Consider any optimal feasible subset $S^* \subseteq \{0, \dots, i-1\}$ for capacity $c$:
  - *Case 1 ($i - 1 \notin S^*$):* Then $S^* \subseteq \{0, \dots, i-2\}$ has weight $\le c$, so its value is at most $K(i-1, c)$. Conversely, the optimal subset for $(i-1, c)$ is feasible for $(i, c)$, so $K(i, c) = K(i-1, c)$.
  - *Case 2 ($i - 1 \in S^*$):* Feasibility requires $w_{i-1} \le c$, and $S' = S^* \setminus \{i - 1\} \subseteq \{0, \dots, i-2\}$ has weight at most $c - w_{i-1}$. By optimal substructure (cut-and-paste), $S'$ must maximize value on $\{0, \dots, i-2\}$ within capacity $c - w_{i-1}$: if some $S''$ had $v(S'') > v(S')$ and $w(S'') \le c - w_{i-1}$, then $S'' \cup \{i-1\}$ would be feasible for $(i, c)$ with value $v(S'') + v_{i-1} > v(S^*)$, contradicting optimality of $S^*$. Hence $v(S^*) = K(i-1, c - w_{i-1}) + v_{i-1}$.
  - Taking the maximum over both exhaustive cases proves $K(i, c)$ equals the optimal value.
- **Reconstruction correctness:** At row $i$ and remaining capacity $c$, if `dp[i][c] == dp[i - 1][c]`, then omitting item $i - 1$ achieves the same optimal value $K(i, c)$; if `dp[i][c] != dp[i - 1][c]`, item $i - 1$ *must* be included in every optimal solution for $(i, c)$, so recording $i - 1$ and reducing $c \leftarrow c - w_{i-1}$ reconstructs a valid optimal subset.

---

### (c) Why Greedy Is Not Optimal (Counter-Example & Arbitrarily Large Gap)

1. **Concrete Counter-Example (against `greedy.py`):**
   Let $W = 10$ with 3 items:
   - Item 0: $(w_0 = 2, v_0 = 20)$, ratio $v_0/w_0 = 10$
   - Item 1: $(w_1 = 5, v_1 = 45)$, ratio $v_1/w_1 = 9$
   - Item 2: $(w_2 = 5, v_2 = 45)$, ratio $v_2/w_2 = 9$
   - **Greedy (`greedy.py`):** Picks Item 0 ($w=2, v=20$), then Item 1 ($w=7, v=65$). Item 2 ($w=5$) cannot fit ($7 + 5 = 12 > 10$), so ratio-greedy returns $65$. The best single item is $45$. Final greedy value: **$65$**.
   - **Optimal (`OPT`):** Picks Items 1 and 2 ($w = 10, v = \mathbf{90}$).
   - **Optimality gap:** $\frac{90 - 65}{90} \times 100\% = 27.78\%$.

2. **Family of Instances with Arbitrarily Large Gap:**
   - **Standard ratio-greedy (without best-single-item check):**
     For any integer $M \ge 2$, let $W = M$ and consider 2 items:
     - Item 0: $(w_0 = 1,\; v_0 = 2)$, ratio $2$
     - Item 1: $(w_1 = M,\; v_1 = M)$, ratio $1$
     Ratio-greedy picks Item 0 ($v = 2$) and cannot fit Item 1, obtaining $2$, whereas $OPT = M$ (picking Item 1). Thus:
     $$\text{Ratio } \frac{OPT}{\text{Greedy}} = \frac{M}{2} \xrightarrow{M \to \infty} \infty, \qquad \text{Gap}(\%) = \frac{M - 2}{M} \times 100\% \xrightarrow{M \to \infty} 100\%.$$
   - **Modified greedy (`greedy.py`, which takes $\max(\text{ratio-greedy}, \text{best single item})$):**
     Including the best-single-item check bounds the worst-case approximation ratio at $2$ (gap $< 50\%$), because if item $k$ is the first item that does not fit, $\text{Greedy} \ge \max(\sum_{j < k} v_j,\; v_k) \ge \frac{1}{2}\left(\sum_{j < k} v_j + v_k\right) \ge \frac{1}{2}OPT$. That $50\%$ bound is tight via the 3-item family with $W = 2M$ ($M \ge 4$):
     - Item 0: $(w_0 = 2,\; v_0 = 3)$, ratio $1.5$
     - Item 1: $(w_1 = M,\; v_1 = M)$, ratio $1$
     - Item 2: $(w_2 = M,\; v_2 = M)$, ratio $1$
     `greedy.py` picks $\{0, 1\}$ with value $M + 3$ (and best single item is $M$), while $OPT = 2M$ (items $\{1, 2\}$):
     $$\text{Gap}(\%) = \frac{2M - (M + 3)}{2M} \times 100\% = \frac{M - 3}{2M} \times 100\% \xrightarrow{M \to \infty} 50\%.$$

---

## 8. Pseudo-Polynomial Complexity & Why the `hard` Level Defeats DP

An algorithm is **polynomial-time** only if its running time is polynomial in the **bit-length** $B$ of its encoded input. In binary representation, storing $n$ items and capacity $W$ requires:
$$B = \Theta\!\left(n + \sum_{i=0}^{n-1} (\log_2 w_i + \log_2 v_i) + \log_2 W\right).$$
Let $b = \lceil \log_2(W + 1) \rceil$ be the bit-length of $W$. Then $W \approx 2^b$, so:
$$O(nW) = O(n \cdot 2^b),$$
which is **exponential in the bit-length $b$ of the capacity parameter $W$**, even though it looks polynomial in the numeric value of $W$. Such algorithms are **pseudo-polynomial** (and 0/1 Knapsack is weakly NP-complete).

**Why the `hard` level in `instance_generator.py` defeats DP even for small $n$:**
- On `easy`, weights are $\le 50$ ($W \approx 12.5 n$). On `medium`, weights are $\le 1{,}000$ ($W \approx 150 n$).
- On `hard`, `instance_generator.py` draws $w_i \in [10{,}000,\; 1{,}000{,}000]$ with $W = \lfloor 0.5 \sum w_i \rfloor \approx 250{,}000 n$ ($b \approx 20\text{–}25$ bits).
- Even at $n = 25$, $W \approx 6.5 \times 10^6$, so the 2D table has $(26)(6.5 \times 10^6) \approx 1.69 \times 10^8$ cells—taking **41.7 s** and **4.26 GiB** RAM (`n=25`).
- At **$n = 30$**, $W \approx 7.9 \times 10^6$, giving $\approx 2.45 \times 10^8$ cells; our memory guard estimates **8.2–8.6 GiB** for Python list pointers and cell integer objects (exceeding safe available RAM on this 15.82 GiB machine) and immediately halts DP with **`MEMOUT`**. At $n = 100$, the 2D table would require **~94–95 GiB**, far beyond physical memory.

---

## 9. Predicted vs. Measured Empirical Growth

All empirical regressions below are fitted directly to the 360 deduplicated records in [experimental_results.csv](results/experimental_results.csv) (means across 3 seeds per `(level, n)`).

### Summary of Empirical Fits

| Algorithm | Theoretical Prediction | Measured Fit (`log2(t)` vs $n$ or `log-log`) | Explanation of Theory vs. Measurement |
|---|---|---|---|
| **Brute Force** | $\Theta(n \cdot 2^n)$ ($\text{base } 2.0^n \times n$) | `easy`: base $2.144^n$ ($R^2 = 0.9994$)<br>`medium`: base $2.048^n$ ($R^2 = 0.99995$)<br>`hard`: base $2.114^n$ ($R^2 = 0.9984$)<br>$c = t / (n \cdot 2^n) \in [1.17, 2.26] \times 10^{-7}\text{ s}$ | Almost exact match: slope $> 1.0$ ($1.03\text{–}1.10$) in $\log_2 t$ directly reflects the inner $n$-factor ($\log_2 n$). Constant $c \approx 1.4 \times 10^{-7}\text{ s/bit-check}$ is set by Python bytecode loop overhead. |
| **Backtracking** | Worst: $O(2^n)$<br>Best: $\Theta(n)$ | `easy`: base $2.005^n$ ($R^2 = 0.9999$)<br>`hard`: base $1.953^n$ ($R^2 = 0.9992$)<br>`medium`: **base $1.779^n$** ($R^2 = 0.9983$) | On `easy`/`hard` ($W = 0.5\sum w_i$), few subsets exceed $W$ early, so nearly the full $2^n$ tree is explored. On `medium` ($W = 0.3\sum w_i$), tighter capacity pruning cuts branches early, dropping the base to $1.779^n$ and allowing $n=35$ to finish in $492\text{ s}$. |
| **Divide & Conquer** | $O(n \cdot 2^{n/2})$ ($\text{base } \sqrt{2} \approx 1.414^n$) | `easy`: base $1.542^n$ ($R^2 = 0.9970$)<br>`medium`: base $1.509^n$ ($R^2 = 0.9945$)<br>`hard`: base $1.517^n$ ($R^2 = 0.9969$) | Slightly steeper than $1.414^n$ due to the linear $O(n)$ factor (`items + [i]` copies and $O(n)$ binary searches) plus **RAM/GC saturation at $n=50$**: $t / (n \cdot 2^{n/2})$ rises from $\sim 5\times 10^{-8}\text{ s}$ ($n=20$) to $\sim 2.6\text{–}5.3 \times 10^{-7}\text{ s}$ ($n=50$) as peak working set reaches **11.0–12.0 GiB**. |
| **Dynamic Prog (2D)** | Fixed $n$: $\Theta(W)$ (slope $1.0$)<br>Fixed level ($W \propto n$): $\Theta(n^2)$ (slope $2.0$) | **Time vs $W$ (fixed $n$):**<br>$n=10$: slope $1.045$ ($R^2=0.9973$)<br>$n=15$: slope $1.026$ ($R^2=0.9993$)<br>$n=20$: slope $1.015$ ($R^2=0.99996$)<br>$n=25$: slope $1.014$ ($R^2=0.9996$)<br>**Time vs $n$:** `easy` $2.376$, `medium` $2.096$ | Fixed-$n$ scaling vs $W$ matches theory to within $1.5\%$. On `easy` vs $n$, the slope ($2.38 > 2.0$) reflects small-table constant/GC/cache transition between $n=10$ ($0.21\text{ ms}$) and $n=100$ ($57.9\text{ ms}$, $24\text{ MiB}$). |
| **Greedy** | $\Theta(n^2)$ (due to nested sort in `greedy.py`) | `easy`: log-log slope **$1.988$** ($R^2=0.9894$)<br>`medium`: slope **$1.712$** ($R^2=0.9713$)<br>`hard`: slope **$1.837$** ($R^2=0.9929$) | Confirms the $\Theta(n^2)$ nested selection loop in `greedy.py` (theoretical slope $2.0$). Slopes slightly below $2.0$ at $n=10\text{–}100$ arise from constant $O(1)$ function-call and list-allocation overhead at sub-millisecond scales ($12\text{ }\mu\text{s}$ at $n=10$ vs $1.0\text{–}1.3\text{ ms}$ at $n=100$). |

### Key Sources of Theory-vs-Practice Gaps

1. **Python Interpreter & Object Overhead:** Each DP cell update or brute-force bit check executes CPython bytecode and allocates boxed `int` objects (~28 bytes each), yielding a constant factor $c \approx 1.3\text{–}1.8 \times 10^{-7}\text{ s}$ per inner iteration (roughly $100\times$ slower than compiled C/C++, moving the 30-minute wall from $n \approx 36$ down to $n = 25\text{–}30$ for `brute_force`).
2. **Memory Hierarchy, Cache & GC Pressure (`divide_conquer` at $n = 50$):** Asymptotics treat RAM access as $O(1)$, but when `divide_conquer` allocates $\sim 3.35 \times 10^7$ Python tuples with copied lists (~11.5 GiB RSS), L3 cache misses, allocator fragmentation, and garbage collection cause a $\sim 5\text{–}10\times$ jump in normalized constant factor $t / (n \cdot 2^{n/2})$ between $n = 25$ and $n = 50$.
3. **Data-Dependent Pruning (`backtracking`):** Worst-case bounds ignore pruning effectiveness. Lowering the capacity ratio from $0.5$ (`easy`/`hard`) to $0.3$ (`medium`) reduces the empirical base from $\sim 2.00^n$ to $1.78^n$—nearly a $100\times$ speedup at $n = 35$ ($492\text{ s}$ vs $>1800\text{ s}$).
4. **Sub-millisecond Fixed Overhead:** At $n = 10$ ($10\text{–}30\text{ }\mu\text{s}$ for `greedy` and `divide_conquer`), fixed Python loop-setup and list-creation costs slightly flatten log-log slopes relative to asymptotic exponents.
