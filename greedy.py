def greedy(weights, values, capacity):
    order = []

    for i in range(len(weights)):
        order.append(i)

    # Sort items by value / weight ratio , from largest to smallest
    for i in range(len(order)):
        for j in range(i + 1, len(order)):
            ratio_i = values[order[i]] / weights[order[i]]
            ratio_j = values[order[j]] / weights[order[j]]

            if ratio_j > ratio_i:
                order[i], order[j] = order[j], order[i]

    total_weight = 0
    total_value = 0
    chosen = []

    for i in order:
        if total_weight + weights[i] <= capacity:
            chosen.append(i)
            total_weight += weights[i]
            total_value += values[i]

    # Compare with the best single item.
    best_item = -1

    for i in range(len(weights)):
        if weights[i] <= capacity:
            if best_item == -1 or values[i] > values[best_item]:
                best_item = i

    if best_item != -1 and values[best_item] > total_value:
        return values[best_item], [best_item]

    return total_value, chosen
