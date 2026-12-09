import random


def generate(n, level, seed):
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
