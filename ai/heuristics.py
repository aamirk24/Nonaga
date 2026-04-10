from itertools import combinations
from game.board import neighbours


WIN_SCORE = 10000

# H2 / H3 settings
ADJACENCY_BONUS = 5
OPPONENT_THREAT_PENALTY = 500

# H1 tie-break / gradient settings
H1_ADJ_TIEBREAK = 0.4
H1_NEAR_WIN_WEIGHT = 0.2

ACTIVE_HEURISTIC = "H1"  # options: H1, H2, H3


def evaluate_state(state, root_player):
    """
    Main heuristic entry point used by minimax/search.
    """
    if ACTIVE_HEURISTIC == "H1":
        return evaluate_state_h1(state, root_player)
    if ACTIVE_HEURISTIC == "H2":
        return evaluate_state_h2(state, root_player)
    return evaluate_state_h3(state, root_player)


def evaluate_state_h1(state, root_player):
    """
    H1 baseline heuristic (updated with richer float scoring).

    Base idea:
      - keep your tokens close together
      - keep opponent tokens spread out

    Added low-cost float tie-breakers:
      - small bonus for adjacent own token pairs
      - small penalty for adjacent opponent token pairs
      - small near-win gradient based on adjacency count

    This gives alpha-beta more score differentiation without changing
    the overall role of H1 as the base heuristic.
    """
    opponent = 2 if root_player == 1 else 1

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

    own_tokens = state.tokens[root_player]
    opp_tokens = state.tokens[opponent]

    own_dist = pairwise_distance_sum(own_tokens)
    opp_dist = pairwise_distance_sum(opp_tokens)

    # Original H1 component
    base_score = opp_dist - own_dist

    # Small float tie-breaker: adjacent pairs
    own_adj = pairwise_adjacency_count(state, own_tokens)
    opp_adj = pairwise_adjacency_count(state, opp_tokens)
    adjacency_tiebreak = H1_ADJ_TIEBREAK * (own_adj - opp_adj)

    # Small float gradient toward locally connected shapes
    own_near = near_win_score(state, own_tokens)
    opp_near = near_win_score(state, opp_tokens)
    near_win_tiebreak = H1_NEAR_WIN_WEIGHT * (own_near - opp_near)

    return base_score + adjacency_tiebreak + near_win_tiebreak


def evaluate_state_h2(state, root_player):
    """
    H2:
    H1 + stronger adjacency bonus.

    H1 already has a small adjacency-based tie-break.
    H2 extends it with a much larger explicit adjacency reward.
    """
    opponent = 2 if root_player == 1 else 1

    base_score = evaluate_state_h1(state, root_player)

    # If H1 already returned terminal values, preserve them
    if base_score >= WIN_SCORE or base_score <= -WIN_SCORE:
        return base_score

    own_adj = pairwise_adjacency_count(state, state.tokens[root_player])
    opp_adj = pairwise_adjacency_count(state, state.tokens[opponent])

    adjacency_score = ADJACENCY_BONUS * (own_adj - opp_adj)

    return base_score + adjacency_score


def evaluate_state_h3(state, root_player):
    """
    H3:
    H2 + opponent threat detection.

    Extends H2 by checking whether the opponent can win in one legal token move.
    If so, applies a large penalty to encourage defensive play.
    """
    opponent = 2 if root_player == 1 else 1

    base_score = evaluate_state_h2(state, root_player)

    # Preserve terminal scores
    if base_score >= WIN_SCORE or base_score <= -WIN_SCORE:
        return base_score

    if opponent_has_immediate_token_win(state, opponent):
        base_score -= OPPONENT_THREAT_PENALTY

    return base_score


def opponent_has_immediate_token_win(state, opponent_player):
    """
    Returns True if opponent_player can create a winning token shape
    in exactly one legal token move.
    """
    token_moves = state.generate_token_moves(opponent_player)

    for token_from, token_to in token_moves:
        sim = state.clone()
        sim.current_player = opponent_player
        sim.awaiting_disc_relocation = False

        try:
            sim.move_token(token_from, token_to)
        except Exception:
            continue

        if sim.check_win(opponent_player):
            return True

    return False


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


def near_win_score(state, tokens):
    """
    Cheap gradient toward connected winning shapes.

    Returns a float based on how many of the three unordered pairs
    are already adjacent.
    """
    return pairwise_adjacency_count(state, tokens) * 0.5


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