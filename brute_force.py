def brute_force(weights, values, capacity):
    n = len(weights)
    best_value = 0
    best_items = []

    for number in range(2 ** n):
        total_weight = 0
        total_value = 0
        chosen = []

        for i in range(n):
            if number & (1 << i):
                total_weight += weights[i]
                total_value += values[i]
                chosen.append(i)

        if total_weight <= capacity and total_value > best_value:
            best_value = total_value
            best_items = chosen

    return best_value, best_items
