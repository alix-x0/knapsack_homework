from bisect import bisect_right


def divide_and_conquer(weights, values, capacity):
    middle = len(weights) // 2

    def make_subsets(start, end):
        subsets = [(0, 0, [])]

        for i in range(start, end):
            new_subsets = []

            for weight, value, items in subsets:
                new_weight = weight + weights[i]
                new_value = value + values[i]

                if new_weight <= capacity:
                    new_subsets.append(
                        (new_weight, new_value, items + [i])
                    )

            subsets += new_subsets

        return subsets

    left = make_subsets(0, middle)
    right = make_subsets(middle, len(weights))
    right.sort(key=lambda item: item[0])

    # Keep only subsets with a better value than lighter subsets.
    useful = []
    best = -1

    for weight, value, items in right:
        if value > best:
            useful.append((weight, value, items))
            best = value

    right_weights = [item[0] for item in useful]
    best_value = 0
    best_items = []

    for left_weight, left_value, left_items in left:
        remaining = capacity - left_weight
        position = bisect_right(right_weights, remaining) - 1

        if position >= 0:
            right_value = useful[position][1]
            total = left_value + right_value

            if total > best_value:
                best_value = total
                best_items = left_items + useful[position][2]

    return best_value, best_items
