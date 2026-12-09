
def dynamic_programming(weights, values, capacity):
    dp = [0] * (capacity + 1)

    for i in range(len(weights)):
        for c in range(capacity, weights[i] - 1, -1):
            new_value = dp[c - weights[i]] + values[i]

            if new_value > dp[c]:
                dp[c] = new_value

    return dp[capacity], []


def dynamic_programming_items(weights, values, capacity):
    n = len(weights)

    # Create the DP table
    dp = []

    for i in range(n + 1):
        row = [0] * (capacity + 1)
        dp.append(row)

    # Fill the table
    for i in range(1, n + 1):
        for c in range(capacity + 1):
            dp[i][c] = dp[i - 1][c]

            if weights[i - 1] <= c:
                value = dp[i - 1][c - weights[i - 1]] + values[i - 1]

                if value > dp[i][c]:
                    dp[i][c] = value

    # Find the selected items
    chosen = []
    c = capacity

    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(i - 1)
            c = c - weights[i - 1]

    chosen.reverse()

    return dp[n][capacity], chosen

