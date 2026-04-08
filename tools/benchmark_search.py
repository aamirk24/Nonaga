import os
import sys
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import alphabeta_with_stats, alphabeta_ordered_with_stats


def run_ab(depth):
    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_with_stats(state, depth=depth, maximising=True)
    t1 = perf_counter()

    return {
        "label": "Alpha-beta negamax",
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats["nodes_evaluated"],
        "time_ms": (t1 - t0) * 1000,
    }


def run_ab_ordered(depth):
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


def main():
    depth = 2

    print(f"Benchmarking alpha-beta ordering from the initial position at depth {depth}...\n")

    initial_state = GameState()
    print("Initial state")
    print("Current player:", initial_state.current_player)
    print("Player 1 tokens:", initial_state.tokens[1])
    print("Player 2 tokens:", initial_state.tokens[2])
    print("Legal full moves in initial state:", len(initial_state.generate_full_moves(initial_state.current_player)))
    print()

    ab = run_ab(depth)
    ordered = run_ab_ordered(depth)

    reduction_pct = 0.0
    if ab["nodes"] > 0:
        reduction_pct = 100.0 * (ab["nodes"] - ordered["nodes"]) / ab["nodes"]

    print(f"{ab['label']}")
    print(f"  nodes evaluated : {ab['nodes']}")
    print(f"  time            : {ab['time_ms']:.2f} ms")
    print(f"  score           : {ab['score']}")
    print(f"  best move       : {ab['best_move']}")
    print()

    print(f"{ordered['label']}")
    print(f"  nodes evaluated : {ordered['nodes']}")
    print(f"  time            : {ordered['time_ms']:.2f} ms")
    print(f"  score           : {ordered['score']}")
    print(f"  best move       : {ordered['best_move']}")
    print()

    print("Comparison")
    print(f"  node reduction  : {reduction_pct:.2f}%")
    if ordered["nodes"] > 0:
        print(f"  ab/ordered ratio: {ab['nodes'] / ordered['nodes']:.2f}x")
    else:
        print("  ab/ordered ratio: inf")


if __name__ == "__main__":
    main()