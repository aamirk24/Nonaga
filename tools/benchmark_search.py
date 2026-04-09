import os
import sys
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import alphabeta_ordered_with_stats, alphabeta_ordered_tt_with_stats


def run_ordered_ab(depth):
    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_ordered_with_stats(state, depth=depth, maximising=True)
    t1 = perf_counter()

    return {
        "label": "Alpha-beta + move ordering",
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats["nodes_evaluated"],
        "time_ms": (t1 - t0) * 1000,
    }


def run_ordered_ab_tt(depth):
    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_ordered_tt_with_stats(state, depth=depth, maximising=True)
    t1 = perf_counter()

    return {
        "label": "Alpha-beta + move ordering + TT",
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats["nodes_evaluated"],
        "time_ms": (t1 - t0) * 1000,
        "tt_hits": stats["tt_hits"],
        "tt_stores": stats["tt_stores"],
        "tt_size": stats["tt_size"],
    }


def main():
    depth = 3

    print(f"Benchmarking transposition table from the initial position at depth {depth}...\n")

    initial_state = GameState()
    print("Initial state")
    print("Current player:", initial_state.current_player)
    print("Player 1 tokens:", initial_state.tokens[1])
    print("Player 2 tokens:", initial_state.tokens[2])
    print("Legal full moves in initial state:", len(initial_state.generate_full_moves(initial_state.current_player)))
    print()

    ordered = run_ordered_ab(depth)
    tt = run_ordered_ab_tt(depth)

    node_reduction_pct = 0.0
    time_reduction_pct = 0.0

    if ordered["nodes"] > 0:
        node_reduction_pct = 100.0 * (ordered["nodes"] - tt["nodes"]) / ordered["nodes"]

    if ordered["time_ms"] > 0:
        time_reduction_pct = 100.0 * (ordered["time_ms"] - tt["time_ms"]) / ordered["time_ms"]

    print(f"{ordered['label']}")
    print(f"  nodes evaluated : {ordered['nodes']}")
    print(f"  time            : {ordered['time_ms']:.2f} ms")
    print(f"  score           : {ordered['score']}")
    print(f"  best move       : {ordered['best_move']}")
    print()

    print(f"{tt['label']}")
    print(f"  nodes evaluated : {tt['nodes']}")
    print(f"  time            : {tt['time_ms']:.2f} ms")
    print(f"  score           : {tt['score']}")
    print(f"  best move       : {tt['best_move']}")
    print(f"  tt hits         : {tt['tt_hits']}")
    print(f"  tt stores       : {tt['tt_stores']}")
    print(f"  tt size         : {tt['tt_size']}")
    print()

    print("Comparison")
    print(f"  node reduction  : {node_reduction_pct:.2f}%")
    print(f"  time reduction  : {time_reduction_pct:.2f}%")
    if tt["nodes"] > 0:
        print(f"  ordered/tt node ratio : {ordered['nodes'] / tt['nodes']:.2f}x")
    else:
        print("  ordered/tt node ratio : inf")
    if tt["time_ms"] > 0:
        print(f"  ordered/tt speed-up   : {ordered['time_ms'] / tt['time_ms']:.2f}x")
    else:
        print("  ordered/tt speed-up   : inf")


if __name__ == "__main__":
    main()