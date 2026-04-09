from itertools import combinations
from game.board import neighbours


WIN_SCORE = 10000
ADJACENCY_BONUS = 5  # H2 bonus per adjacent own pair
ACTIVE_HEURISTIC = "H2"  # change to "H1" if you want to benchmark baseline again


def evaluate_state(state, root_player):
    """
    Main heuristic entry point used by minimax/search.
    """
    if ACTIVE_HEURISTIC == "H1":
        return evaluate_state_h1(state, root_player)

    return evaluate_state_h2(state, root_player)


def evaluate_state_h1(state, root_player):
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


def evaluate_state_h2(state, root_player):
    """
    H2 heuristic.

    Extends H1 by adding:
      + ADJACENCY_BONUS for each adjacent own token pair
      - ADJACENCY_BONUS for each adjacent opponent token pair

    This rewards keeping tokens together, which supports all three win shapes:
    line, triangle, and tick.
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

    own_adj = pairwise_adjacency_count(state, state.tokens[root_player])
    opp_adj = pairwise_adjacency_count(state, state.tokens[opponent])

    distance_score = opp_dist - own_dist
    adjacency_score = ADJACENCY_BONUS * (own_adj - opp_adj)

    return distance_score + adjacency_score


def pairwise_distance_sum(tokens):
    """
    Sum of the 3 pairwise hex distances between a player's 3 tokens.
    """
    total = 0
    for a, b in combinations(tokens, 2):
        total += hex_distance(a, b)
    return total


def pairwise_adjacency_count(state, tokens):
    """
    Count how many unordered token pairs are hex-adjacent.
    With 3 tokens, the maximum is 3 pairs.
    """
    count = 0
    for a, b in combinations(tokens, 2):
        if b in neighbours(state.board, *a):
            count += 1
    return count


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