import math
from time import perf_counter

from ai.heuristics import evaluate_state
from game.board import neighbours, step_in_direction


WIN_SCORE = 10000

TT_EXACT = "EXACT"
TT_LOWER = "LOWER"
TT_UPPER = "UPPER"

# --------------------------------------------------
# Search-mode configuration
# --------------------------------------------------

USE_PRUNED_SEARCH = False
PRUNED_MAX_RELOCS = 5


def configure_search(use_pruned_search=None, pruned_max_relocs=None):
    """
    Configure whether search should use approximate relocation pruning.

    This affects SEARCH ONLY.
    Exact engine/UI/test logic should continue using generate_full_moves().
    """
    global USE_PRUNED_SEARCH, PRUNED_MAX_RELOCS

    if use_pruned_search is not None:
        USE_PRUNED_SEARCH = use_pruned_search

    if pruned_max_relocs is not None:
        PRUNED_MAX_RELOCS = pruned_max_relocs


def generate_search_moves(node):
    """
    Search-only move generation.

    Exact rules/UI should still use generate_full_moves().
    Search can optionally use the pruned generator.
    """
    if USE_PRUNED_SEARCH:
        return node.generate_full_moves_pruned(
            node.current_player,
            max_relocs=PRUNED_MAX_RELOCS
        )

    return node.generate_full_moves(node.current_player)


class SearchTimeout(Exception):
    pass


def maybe_raise_timeout(deadline):
    if deadline is not None and perf_counter() >= deadline:
        raise SearchTimeout()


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
    Fallback score if a side has no legal search moves.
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


def _has_winning_shape(state, tokens):
    """
    Cheap win-shape check on a hypothetical token set.
    Mirrors the corrected GameState.check_win geometry closely enough
    for move ordering.
    """
    if len(tokens) != 3:
        return False

    token_set = set(tokens)
    a, b, c = tokens

    def are_adjacent(p1, p2):
        return p2 in neighbours(state.board, *p1)

    # Straight line on actual hex directions
    for start in tokens:
        for direction_index in range(6):
            p1 = step_in_direction(start[0], start[1], direction_index)
            p2 = step_in_direction(p1[0], p1[1], direction_index)

            if p1 in token_set and p2 in token_set:
                return True

    # Triangle
    ab = are_adjacent(a, b)
    bc = are_adjacent(b, c)
    ac = are_adjacent(a, c)
    if ab and bc and ac:
        return True

    # Tick
    adjacency_counts = []
    for t in tokens:
        count = sum(are_adjacent(t, other) for other in tokens if other != t)
        adjacency_counts.append(count)

    return sorted(adjacency_counts) == [1, 1, 2]


def move_order_key(state, move, root_player):
    """
    Cheap static move ordering.

    Priority:
      1. immediate winning token shapes first
      2. moves that reduce the mover's pairwise token distance
      3. disc placements closer to the mover's resulting token cluster
      4. slight tie-break in favour of the root player
    """
    mover = state.current_player
    tokens_before = list(state.tokens[mover])

    token_from = move["token_from"]
    token_to = move["token_to"]
    disc_to = move["disc_to"]

    tokens_after = [t for t in tokens_before if t != token_from]
    tokens_after.append(token_to)

    winning_now = 1 if _has_winning_shape(state, tokens_after) else 0

    before_dist = pairwise_distance_sum_positions(tokens_before)
    after_dist = pairwise_distance_sum_positions(tokens_after)
    proximity_gain = before_dist - after_dist

    disc_bonus = -sum(hex_distance(disc_to, t) for t in tokens_after)
    root_bonus = 1 if mover == root_player else 0

    return (winning_now, proximity_gain, disc_bonus, root_bonus)


def transposition_key(state):
    """
    Position cache key.

    Includes current_player and last_moved_disc for correctness. Omitting them
    can merge positions that look identical on the grid but have different legal
    continuations because of turn-to-move or protected-disc state.
    """
    board_key = tuple(state.board.grid.flatten())
    p1_key = tuple(sorted(tuple(t) for t in state.tokens[1]))
    p2_key = tuple(sorted(tuple(t) for t in state.tokens[2]))

    return hash((
        board_key,
        p1_key,
        p2_key,
        state.current_player,
        state.board.last_moved_disc,
        state.awaiting_disc_relocation,
        state.game_over,
        state.winner,
    ))


def order_moves(state, legal_moves, root_player, tt_move=None):
    """
    Order moves cheaply without constructing child states.
    Cached best move from TT is searched first if available.
    """
    def sort_key(move):
        tt_bonus = 1 if tt_move is not None and move == tt_move else 0
        return (tt_bonus,) + move_order_key(state, move, root_player)

    legal_moves.sort(key=sort_key, reverse=True)
    return legal_moves


def _minimax(node, depth_left, maximising_now, root_player, stats, deadline=None):
    maybe_raise_timeout(deadline)
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return term, None

    if depth_left == 0:
        return evaluate_state(node, root_player), None

    legal_moves = generate_search_moves(node)

    if not legal_moves:
        return no_move_score(node, root_player), None

    if maximising_now:
        best_score = -math.inf
        best_move = None

        for move in legal_moves:
            maybe_raise_timeout(deadline)
            child = apply_full_move(node, move)
            score, _ = _minimax(
                child,
                depth_left - 1,
                False,
                root_player,
                stats,
                deadline=deadline
            )

            if score > best_score:
                best_score = score
                best_move = move

        return best_score, best_move

    best_score = math.inf
    best_move = None

    for move in legal_moves:
        maybe_raise_timeout(deadline)
        child = apply_full_move(node, move)
        score, _ = _minimax(
            child,
            depth_left - 1,
            True,
            root_player,
            stats,
            deadline=deadline
        )

        if score < best_score:
            best_score = score
            best_move = move

    return best_score, best_move


def minimax(state, depth, maximising=True):
    score, best_move, _stats = minimax_with_stats(state, depth, maximising)
    return score, best_move


def minimax_with_stats(state, depth, maximising=True, deadline=None):
    root_player = get_root_player(state, maximising)
    stats = {"nodes_evaluated": 0}

    score, best_move = _minimax(
        state,
        depth,
        maximising,
        root_player,
        stats,
        deadline=deadline
    )

    return score, best_move, stats


def _negamax_alphabeta(node, depth_left, alpha, beta, color, root_player, stats, deadline=None):
    """
    Negamax with alpha-beta pruning.
    Unordered baseline.
    """
    maybe_raise_timeout(deadline)
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return color * term, None

    if depth_left == 0:
        return color * evaluate_state(node, root_player), None

    legal_moves = generate_search_moves(node)

    if not legal_moves:
        return color * no_move_score(node, root_player), None

    best_score = -math.inf
    best_move = None

    for move in legal_moves:
        maybe_raise_timeout(deadline)
        child = apply_full_move(node, move)

        child_score, _ = _negamax_alphabeta(
            child,
            depth_left - 1,
            -beta,
            -alpha,
            -color,
            root_player,
            stats,
            deadline=deadline
        )

        score = -child_score

        if score > best_score:
            best_score = score
            best_move = move

        alpha = max(alpha, score)
        if alpha >= beta:
            break

    return best_score, best_move


def _negamax_alphabeta_ordered(node, depth_left, alpha, beta, color, root_player, stats, deadline=None):
    """
    Negamax with alpha-beta pruning and cheap move ordering.
    """
    maybe_raise_timeout(deadline)
    stats["nodes_evaluated"] += 1

    term = terminal_score(node, root_player)
    if term is not None:
        return color * term, None

    if depth_left == 0:
        return color * evaluate_state(node, root_player), None

    legal_moves = generate_search_moves(node)

    if not legal_moves:
        return color * no_move_score(node, root_player), None

    order_moves(node, legal_moves, root_player)

    best_score = -math.inf
    best_move = None

    for move in legal_moves:
        maybe_raise_timeout(deadline)
        child = apply_full_move(node, move)

        child_score, _ = _negamax_alphabeta_ordered(
            child,
            depth_left - 1,
            -beta,
            -alpha,
            -color,
            root_player,
            stats,
            deadline=deadline
        )

        score = -child_score

        if score > best_score:
            best_score = score
            best_move = move

        alpha = max(alpha, score)
        if alpha >= beta:
            break

    return best_score, best_move


def _negamax_alphabeta_ordered_tt(node, depth_left, alpha, beta, color, root_player, stats, tt, deadline=None):
    """
    Negamax with alpha-beta pruning, cheap move ordering, and a transposition table.
    """
    maybe_raise_timeout(deadline)
    stats["nodes_evaluated"] += 1

    key = transposition_key(node)
    alpha_orig = alpha
    beta_orig = beta
    tt_move = None

    entry = tt.get(key)
    if entry is not None:
        stats["tt_hits"] += 1
        tt_move = entry.get("best_move")

        if entry["depth"] >= depth_left:
            if entry["flag"] == TT_EXACT:
                return entry["score"], entry.get("best_move")
            if entry["flag"] == TT_LOWER:
                alpha = max(alpha, entry["score"])
            elif entry["flag"] == TT_UPPER:
                beta = min(beta, entry["score"])

            if alpha >= beta:
                return entry["score"], entry.get("best_move")

    term = terminal_score(node, root_player)
    if term is not None:
        return color * term, None

    if depth_left == 0:
        return color * evaluate_state(node, root_player), None

    legal_moves = generate_search_moves(node)

    if not legal_moves:
        return color * no_move_score(node, root_player), None

    order_moves(node, legal_moves, root_player, tt_move=tt_move)

    best_score = -math.inf
    best_move = None

    for move in legal_moves:
        maybe_raise_timeout(deadline)
        child = apply_full_move(node, move)

        child_score, _ = _negamax_alphabeta_ordered_tt(
            child,
            depth_left - 1,
            -beta,
            -alpha,
            -color,
            root_player,
            stats,
            tt,
            deadline=deadline
        )

        score = -child_score

        if score > best_score:
            best_score = score
            best_move = move

        alpha = max(alpha, score)
        if alpha >= beta:
            break

    flag = TT_EXACT
    if best_score <= alpha_orig:
        flag = TT_UPPER
    elif best_score >= beta_orig:
        flag = TT_LOWER

    tt[key] = {
        "score": best_score,
        "depth": depth_left,
        "flag": flag,
        "best_move": best_move,
    }
    stats["tt_stores"] += 1

    return best_score, best_move


def alphabeta(state, depth, maximising=True):
    score, best_move, _stats = alphabeta_with_stats(state, depth, maximising)
    return score, best_move


def alphabeta_with_stats(state, depth, maximising=True, deadline=None):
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
        stats,
        deadline=deadline
    )

    return score, best_move, stats


def alphabeta_ordered(state, depth, maximising=True):
    score, best_move, _stats = alphabeta_ordered_with_stats(state, depth, maximising)
    return score, best_move


def alphabeta_ordered_with_stats(state, depth, maximising=True, deadline=None):
    """
    Alpha-beta negamax with cheap move ordering.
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
        stats,
        deadline=deadline
    )

    return score, best_move, stats


def alphabeta_ordered_tt(state, depth, maximising=True):
    score, best_move, _stats = alphabeta_ordered_tt_with_stats(state, depth, maximising)
    return score, best_move


def alphabeta_ordered_tt_with_stats(state, depth, maximising=True, deadline=None, tt=None):
    """
    Alpha-beta negamax with cheap move ordering and a transposition table.
    Returns:
        (score, best_move, {
            "nodes_evaluated": ...,
            "tt_hits": ...,
            "tt_stores": ...,
            "tt_size": ...
        })
    """
    root_player = get_root_player(state, maximising)
    color = 1 if maximising else -1
    tt = {} if tt is None else tt

    stats = {
        "nodes_evaluated": 0,
        "tt_hits": 0,
        "tt_stores": 0,
        "tt_size": 0,
    }

    score, best_move = _negamax_alphabeta_ordered_tt(
        state,
        depth,
        -math.inf,
        math.inf,
        color,
        root_player,
        stats,
        tt,
        deadline=deadline
    )

    stats["tt_size"] = len(tt)
    return score, best_move, stats


def iterative_deepening(
    state,
    time_budget_sec=2.0,
    maximising=True,
    max_depth=99,
    use_ordering=True,
    use_transposition_table=True
):
    """
    Iterative deepening search with a hard time budget.
    """
    start = perf_counter()
    deadline = start + time_budget_sec

    best_score = None
    best_move = None
    deepest_completed_depth = 0
    total_nodes = 0
    total_tt_hits = 0
    total_tt_stores = 0
    timed_out = False

    shared_tt = {} if use_transposition_table else None

    if use_transposition_table and use_ordering:
        search_fn = alphabeta_ordered_tt_with_stats
    elif use_ordering:
        search_fn = alphabeta_ordered_with_stats
    else:
        search_fn = alphabeta_with_stats

    for depth in range(1, max_depth + 1):
        try:
            if search_fn is alphabeta_ordered_tt_with_stats:
                score, move, stats = search_fn(
                    state,
                    depth=depth,
                    maximising=maximising,
                    deadline=deadline,
                    tt=shared_tt
                )
            else:
                score, move, stats = search_fn(
                    state,
                    depth=depth,
                    maximising=maximising,
                    deadline=deadline
                )

            total_nodes += stats["nodes_evaluated"]
            total_tt_hits += stats.get("tt_hits", 0)
            total_tt_stores += stats.get("tt_stores", 0)

            if move is not None:
                best_score = score
                best_move = move
                deepest_completed_depth = depth

            if score is not None and abs(score) >= WIN_SCORE:
                break

        except SearchTimeout:
            timed_out = True
            break

    elapsed_ms = (perf_counter() - start) * 1000

    if best_move is None:
        legal_moves = generate_search_moves(state)
        if legal_moves:
            best_move = legal_moves[0]
            best_score = 0
        else:
            best_move = None
            best_score = -WIN_SCORE if state.current_player == get_root_player(state, maximising) else WIN_SCORE

    stats = {
        "nodes_evaluated": total_nodes,
        "deepest_completed_depth": deepest_completed_depth,
        "time_ms": elapsed_ms,
        "timed_out": timed_out,
        "time_budget_sec": time_budget_sec,
        "used_ordering": use_ordering,
        "used_transposition_table": use_transposition_table,
        "used_pruned_search": USE_PRUNED_SEARCH,
        "pruned_max_relocs": PRUNED_MAX_RELOCS,
        "tt_hits": total_tt_hits,
        "tt_stores": total_tt_stores,
        "tt_size": len(shared_tt) if shared_tt is not None else 0,
    }

    return best_score, best_move, stats