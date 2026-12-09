0/1 KNAPSACK - SIMPLE PYTHON VERSION

Files:
- brute_force.py
- backtracking.py
- divide_conquer.py
- greedy.py
- dynamic_prog.py
- instance_generator.py
- verification.py
- main.py

Run all algorithms:
python main.py --level easy --n 10 --seed 1 --algorithm all

Run one algorithm:
python main.py --level easy --n 10 --seed 1 --algorithm greedy

Available algorithms:
brute_force, backtracking, divide_conquer, greedy, dynamic_prog

Start with small n for brute force and backtracking because they can take
a very long time. Dynamic programming uses a lot of memory when capacity
is very large.

The 1D dynamic programming function returns the best value but does not
reconstruct the chosen items. The 2D version used by main.py returns both.
