import argparse
import time

from brute_force import brute_force
from backtracking import backtracking
from divide_conquer import divide_and_conquer
from greedy import greedy
from dynamic_prog import dynamic_programming_items
from instance_generator import generate
from verification import verify


algorithms = {
    "brute_force": brute_force,
    "backtracking": backtracking,
    "divide_conquer": divide_and_conquer,
    "greedy": greedy,
    "dynamic_prog": dynamic_programming_items
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", default="easy",
                        choices=["easy", "medium", "hard"])
    parser.add_argument("--n", type=int, default=10)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--algorithm", default="all")
    args = parser.parse_args()

    weights, values, capacity = generate(args.n, args.level, args.seed)

    if args.algorithm == "all":
        names = algorithms.keys()
    else:
        names = [args.algorithm]

    for name in names:
        if name not in algorithms:
            print("Unknown algorithm:", name)
            continue

        start = time.perf_counter()
        result = algorithms[name](weights, values, capacity)
        elapsed = time.perf_counter() - start

        valid = verify(weights, values, capacity, result)

        print(name)
        print("Best value:", result[0])
        print("Chosen items:", result[1])
        print("Time:", round(elapsed, 6), "seconds")
        print("Valid:", valid)
        print()


if __name__ == "__main__":
    main()
