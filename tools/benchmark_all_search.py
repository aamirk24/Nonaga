import os
import sys
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import (
    minimax_with_stats,
    alphabeta_with_stats,
    alphabeta_ordered_with_stats,
    alphabeta_ordered_tt_with_stats,
)


DEPTH = 2


def run_search(label, search_fn, depth):
    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = search_fn(state, depth=depth, maximising=True)
    t1 = perf_counter()

    return {
        "label": label,
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats.get("nodes_evaluated", 0),
        "time_ms": (t1 - t0) * 1000,
        "tt_hits": stats.get("tt_hits", 0),
        "tt_stores": stats.get("tt_stores", 0),
        "tt_size": stats.get("tt_size", 0),
    }


def print_result(result):
    print(result["label"])
    print(f"  nodes evaluated : {result['nodes']}")
    print(f"  time            : {result['time_ms']:.2f} ms")
    print(f"  score           : {result['score']}")
    print(f"  best move       : {result['best_move']}")

    if result["tt_hits"] or result["tt_stores"] or result["tt_size"]:
        print(f"  tt hits         : {result['tt_hits']}")
        print(f"  tt stores       : {result['tt_stores']}")
        print(f"  tt size         : {result['tt_size']}")

    print()


def compare_to_baseline(results, baseline_label):
    baseline = None
    for result in results:
        if result["label"] == baseline_label:
            baseline = result
            break

    if baseline is None:
        return

    print(f"Comparison against: {baseline_label}")
    print()

    for result in results:
        if result["label"] == baseline_label:
            continue

        node_reduction = 0.0
        time_reduction = 0.0
        node_ratio = float("inf")
        speedup = float("inf")

        if baseline["nodes"] > 0:
            node_reduction = 100.0 * (baseline["nodes"] - result["nodes"]) / baseline["nodes"]

        if result["nodes"] > 0:
            node_ratio = baseline["nodes"] / result["nodes"]

        if baseline["time_ms"] > 0:
            time_reduction = 100.0 * (baseline["time_ms"] - result["time_ms"]) / baseline["time_ms"]

        if result["time_ms"] > 0:
            speedup = baseline["time_ms"] / result["time_ms"]

        print(result["label"])
        print(f"  node reduction  : {node_reduction:.2f}%")
        print(f"  node ratio      : {node_ratio:.2f}x")
        print(f"  time reduction  : {time_reduction:.2f}%")
        print(f"  speed-up        : {speedup:.2f}x")
        print()


def main():
    print(f"Benchmarking all search variants from the initial position at depth {DEPTH}...\n")

    initial_state = GameState()
    print("Initial state")
    print("Current player:", initial_state.current_player)
    print("Player 1 tokens:", initial_state.tokens[1])
    print("Player 2 tokens:", initial_state.tokens[2])
    print("Legal full moves in initial state:", len(initial_state.generate_full_moves(initial_state.current_player)))
    print()

    results = []

    # 1. Plain minimax
    results.append(
        run_search(
            "Normal minimax",
            minimax_with_stats,
            DEPTH
        )
    )

    # 2. Alpha-beta pruned minimax
    # In your current implementation, this is the same as alpha-beta minimax.
    results.append(
        run_search(
            "Alpha-beta pruned minimax",
            alphabeta_with_stats,
            DEPTH
        )
    )

    # 3. Alpha-beta pruned with move ordering
    results.append(
        run_search(
            "Alpha-beta pruned + move ordering",
            alphabeta_ordered_with_stats,
            DEPTH
        )
    )

    # 4. Alpha-beta pruned with move ordering + TT
    results.append(
        run_search(
            "Alpha-beta pruned + move ordering + TT",
            alphabeta_ordered_tt_with_stats,
            DEPTH
        )
    )

    for result in results:
        print_result(result)

    compare_to_baseline(results, "Normal minimax")


if __name__ == "__main__":
    main()