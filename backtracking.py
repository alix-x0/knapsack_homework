def backtracking(weights, values, capacity):
    best_value = 0
    best_items = []
    chosen = []

    def search(i, weight, value):
        nonlocal best_value, best_items

        if weight > capacity:
            return

        if i == len(weights):
            if value > best_value:
                best_value = value
                best_items = chosen.copy()
            return

        # Do not take item i
        search(i + 1, weight, value)

        # Take item i
        chosen.append(i)
        search(i + 1, weight + weights[i], value + values[i])
        chosen.pop()

    search(0, 0, 0)
    return best_value, best_items
