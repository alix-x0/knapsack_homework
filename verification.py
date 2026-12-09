def verify(weights, values, capacity, result):
    best_value, chosen_items = result

    total_weight = 0
    total_value = 0

    for i in chosen_items:
        total_weight += weights[i]
        total_value += values[i]

    if total_weight <= capacity and total_value == best_value:
        return True

    return False
