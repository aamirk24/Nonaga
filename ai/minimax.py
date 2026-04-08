import math
from ai.heuristics import evaluate_state


WIN_SCORE = 10000


def opponent(player):
    return 2 if player == 1 else 1


def apply_full_move(state, move):
    """
    Apply one full move to a cloned GameState using engine methods only.
    Never writes directly to the board grid.
    """
    sim = state.clone()
    sim.current_player = state.current_player
    sim.awaiting_disc_relocation = False

    sim.move_token(move["token_from"], move["token_to"])
    sim.relocate_disc(move["disc_from"], move["disc_to"])

    return sim


def terminal_score(state, root_player):
    """
    Return terminal utility from the root player's perspective.
    """
    if not state.game_over:
        return None

    if state.winner == root_player:
        return WIN_SCORE
    return -WIN_SCORE


def no_move_score(state, root_player):
    """
    Fallback score if a side has no legal full moves.
    """
    if state.current_player == root_player:
        return -WIN_SCORE
    return WIN_SCORE


def get_root_player(state, maximising):
    if maximising:
        return state.current_player
    return opponent(state.current_player)


def pairwise_distance_sum_positions(tokens):
    total = 0
    for i in range(len(tokens)):
        for j in range(i + 1, len(tokens)):
            total += hex_distance(tokens[i], tokens[j])
    return total


def hex_distance(a, b):
    ax, ay, az = oddr_to_cube(a[0], a[1])
    bx, by, bz = oddr_to_cube(b[0], b[1])

    return max(
        abs(ax - bx),
        abs(ay - by),
        abs(az - bz),
    )


def oddr_to_cube(row, col):
    x = col - (row - (row & 1)) // 2
    z = row
    y = -x - z
    return x, y, z


# Expensive Move Ordering

# def move_order_key(node, child, root_player):
#     """
#     Ordering priority:
#       1. immediate winning moves first
#       2. moves that reduce the current player's pairwise token distance
#       3. then heuristic score from root player's perspective
#     """
#     mover = node.current_player
#
#     # Hard priority for immediate wins
#     if child.game_over and child.winner == mover:
#         return (2, 0, WIN_SCORE)
#
#     before_dist = pairwise_distance_sum_positions(node.tokens[mover])
#     after_dist = pairwise_distance_sum_positions(child.tokens[mover])
#
#     # Positive if this move improved proximity
#     proximity_improvement = before_dist - after_dist
#
#     heuristic_score = evaluate_state(child, root_player)
#
#     return (1, proximity_improvement, heuristic_score)


def _minimax(node, depth_left, maximising_now, root_player, stats):
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return term, None

    if depth_left == 0:
        return evaluate_state(node, root_player), None

    legal_moves = node.generate_full_moves(node.current_player)

    if not legal_moves:
        return no_move_score(node, root_player), None

    if maximising_now:
        best_score = -math.inf
        best_move = None

        for move in legal_moves:
            child = apply_full_move(node, move)
            score, _ = _minimax(child, depth_left - 1, False, root_player, stats)

            if score > best_score:
                best_score = score
                best_move = move

        return best_score, best_move

    best_score = math.inf
    best_move = None

    for move in legal_moves:
        child = apply_full_move(node, move)
        score, _ = _minimax(child, depth_left - 1, True, root_player, stats)

        if score < best_score:
            best_score = score
            best_move = move

    return best_score, best_move


def minimax(state, depth, maximising=True):
    score, best_move, _stats = minimax_with_stats(state, depth, maximising)
    return score, best_move


def minimax_with_stats(state, depth, maximising=True):
    root_player = get_root_player(state, maximising)
    stats = {"nodes_evaluated": 0}

    score, best_move = _minimax(
        state,
        depth,
        maximising,
        root_player,
        stats
    )

    return score, best_move, stats


def _negamax_alphabeta(node, depth_left, alpha, beta, color, root_player, stats):
    """
    Negamax with alpha-beta pruning.
    Unordered baseline.
    """
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return color * term, None

    if depth_left == 0:
        return color * evaluate_state(node, root_player), None

    legal_moves = node.generate_full_moves(node.current_player)

    if not legal_moves:
        return color * no_move_score(node, root_player), None

    best_score = -math.inf
    best_move = None

    for move in legal_moves:
        child = apply_full_move(node, move)

        child_score, _ = _negamax_alphabeta(
            child,
            depth_left - 1,
            -beta,
            -alpha,
            -color,
            root_player,
            stats
        )

        score = -child_score

        if score > best_score:
            best_score = score
            best_move = move

        alpha = max(alpha, score)
        if alpha >= beta:
            break

    return best_score, best_move


def _negamax_alphabeta_ordered(node, depth_left, alpha, beta, color, root_player, stats):
    """
    Negamax with alpha-beta pruning and move ordering:
      - winning moves first
      - then proximity-improving moves
      - then by heuristic score
    """
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return color * term, None

    if depth_left == 0:
        return color * evaluate_state(node, root_player), None

    legal_moves = node.generate_full_moves(node.current_player)

    if not legal_moves:
        return color * no_move_score(node, root_player), None

    ordered_children = []
    for move in legal_moves:
        child = apply_full_move(node, move)
        key = move_order_key(node, child, root_player)
        ordered_children.append((key, move, child))

    # Search strongest-looking moves first
    ordered_children.sort(key=lambda item: item[0], reverse=True)

    best_score = -math.inf
    best_move = None

    for _key, move, child in ordered_children:
        child_score, _ = _negamax_alphabeta_ordered(
            child,
            depth_left - 1,
            -beta,
            -alpha,
            -color,
            root_player,
            stats
        )

        score = -child_score

        if score > best_score:
            best_score = score
            best_move = move

        alpha = max(alpha, score)
        if alpha >= beta:
            break

    return best_score, best_move


def alphabeta(state, depth, maximising=True):
    score, best_move, _stats = alphabeta_with_stats(state, depth, maximising)
    return score, best_move


def alphabeta_with_stats(state, depth, maximising=True):
    """
    Alpha-beta negamax without move ordering.
    Returns:
        (score, best_move, {"nodes_evaluated": ...})
    """
    root_player = get_root_player(state, maximising)
    color = 1 if maximising else -1
    stats = {"nodes_evaluated": 0}

    score, best_move = _negamax_alphabeta(
        state,
        depth,
        -math.inf,
        math.inf,
        color,
        root_player,
        stats
    )

    return score, best_move, stats


def alphabeta_ordered(state, depth, maximising=True):
    score, best_move, _stats = alphabeta_ordered_with_stats(state, depth, maximising)
    return score, best_move


def alphabeta_ordered_with_stats(state, depth, maximising=True):
    """
    Alpha-beta negamax with move ordering.
    Returns:
        (score, best_move, {"nodes_evaluated": ...})
    """
    root_player = get_root_player(state, maximising)
    color = 1 if maximising else -1
    stats = {"nodes_evaluated": 0}

    score, best_move = _negamax_alphabeta_ordered(
        state,
        depth,
        -math.inf,
        math.inf,
        color,
        root_player,
        stats
    )

    return score, best_move, stats