from itertools import combinations


WIN_SCORE = 10000


def evaluate_state(state, root_player):
    """
    H1 baseline heuristic.

    Score from the root player's perspective:
      - immediate win  => +10000
      - immediate loss => -10000
      - otherwise      => opponent pairwise distance sum - own pairwise distance sum

    Lower pairwise distance between your own 3 tokens is better.
    So a higher final score is better for root_player.
    """
    opponent = 2 if root_player == 1 else 1

    # Terminal / winning-position check first
    if state.game_over:
        if state.winner == root_player:
            return WIN_SCORE
        if state.winner == opponent:
            return -WIN_SCORE
        return 0

    # Safety check in case a winning shape exists but game_over was not set yet
    if state.check_win(root_player):
        return WIN_SCORE
    if state.check_win(opponent):
        return -WIN_SCORE

    own_dist = pairwise_distance_sum(state.tokens[root_player])
    opp_dist = pairwise_distance_sum(state.tokens[opponent])

    # Lower own distance is better, higher opponent distance is better
    return opp_dist - own_dist


def pairwise_distance_sum(tokens):
    """
    Sum of the 3 pairwise hex distances between a player's 3 tokens.
    """
    total = 0
    for a, b in combinations(tokens, 2):
        total += hex_distance(a, b)
    return total


def hex_distance(a, b):
    """
    Hex Manhattan distance on an odd-r offset grid.
    Converts (row, col) -> cube coordinates, then uses cube distance.
    """
    ax, ay, az = oddr_to_cube(a[0], a[1])
    bx, by, bz = oddr_to_cube(b[0], b[1])

    return max(
        abs(ax - bx),
        abs(ay - by),
        abs(az - bz),
    )


def oddr_to_cube(row, col):
    """
    Convert odd-r offset coordinates (odd rows shifted right)
    to cube coordinates.
    """
    x = col - (row - (row & 1)) // 2
    z = row
    y = -x - z
    return x, y, z