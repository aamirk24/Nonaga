import os
import sys
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ai.minimax as minimax_module
from game.game_state import GameState
from ai.minimax import alphabeta_ordered_with_stats, alphabeta_ordered_tt_with_stats


def run_ordered_ab(depth, use_pruned=False, max_relocs=5):
    minimax_module.configure_search(
        use_pruned_search=use_pruned,
        pruned_max_relocs=max_relocs
    )

    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_ordered_with_stats(
        state,
        depth=depth,
        maximising=True
    )
    t1 = perf_counter()

    label = "Alpha-beta + move ordering"
    if use_pruned:
        label += f" + relocation pruning (top {max_relocs})"

    return {
        "label": label,
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats["nodes_evaluated"],
        "time_ms": (t1 - t0) * 1000,
    }


def run_ordered_ab_tt(depth, use_pruned=False, max_relocs=5):
    minimax_module.configure_search(
        use_pruned_search=use_pruned,
        pruned_max_relocs=max_relocs
    )

    state = GameState()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_ordered_tt_with_stats(
        state,
        depth=depth,
        maximising=True
    )
    t1 = perf_counter()

    label = "Alpha-beta + move ordering + TT"
    if use_pruned:
        label += f" + relocation pruning (top {max_relocs})"

    return {
        "label": label,
        "depth": depth,
        "score": score,
        "best_move": best_move,
        "nodes": stats["nodes_evaluated"],
        "time_ms": (t1 - t0) * 1000,
        "tt_hits": stats["tt_hits"],
        "tt_stores": stats["tt_stores"],
        "tt_size": stats["tt_size"],
    }


def print_result(result):
    print(f"{result['label']}")
    print(f"  nodes evaluated : {result['nodes']}")
    print(f"  time            : {result['time_ms']:.2f} ms")
    print(f"  score           : {result['score']}")
    print(f"  best move       : {result['best_move']}")

    if "tt_hits" in result:
        print(f"  tt hits         : {result['tt_hits']}")
        print(f"  tt stores       : {result['tt_stores']}")
        print(f"  tt size         : {result['tt_size']}")

    print()


def print_comparison(baseline, other):
    node_reduction_pct = 0.0
    time_reduction_pct = 0.0

    if baseline["nodes"] > 0:
        node_reduction_pct = 100.0 * (baseline["nodes"] - other["nodes"]) / baseline["nodes"]

    if baseline["time_ms"] > 0:
        time_reduction_pct = 100.0 * (baseline["time_ms"] - other["time_ms"]) / baseline["time_ms"]

    print(f"Comparison vs {baseline['label']}")
    print(f"  compared variant     : {other['label']}")
    print(f"  node reduction       : {node_reduction_pct:.2f}%")
    print(f"  time reduction       : {time_reduction_pct:.2f}%")
    if other["nodes"] > 0:
        print(f"  baseline/other nodes : {baseline['nodes'] / other['nodes']:.2f}x")
    else:
        print("  baseline/other nodes : inf")
    if other["time_ms"] > 0:
        print(f"  baseline/other speed : {baseline['time_ms'] / other['time_ms']:.2f}x")
    else:
        print("  baseline/other speed : inf")
    print()


def main():
    depth = 1
    pruned_max_relocs = 10

    print(f"Benchmarking search variants from the initial position at depth {depth}...\n")

    initial_state = GameState()
    print("Initial state")
    print("Current player:", initial_state.current_player)
    print("Player 1 tokens:", initial_state.tokens[1])
    print("Player 2 tokens:", initial_state.tokens[2])
    print("Exact legal full moves in initial state:", len(initial_state.generate_full_moves(initial_state.current_player)))
    print("Pruned search moves in initial state:", len(initial_state.generate_full_moves_pruned(initial_state.current_player, max_relocs=pruned_max_relocs)))
    print()

    exact_ordered = run_ordered_ab(depth, use_pruned=False)
    exact_tt = run_ordered_ab_tt(depth, use_pruned=False)

    pruned_ordered = run_ordered_ab(depth, use_pruned=True, max_relocs=pruned_max_relocs)
    pruned_tt = run_ordered_ab_tt(depth, use_pruned=True, max_relocs=pruned_max_relocs)

    print_result(exact_ordered)
    print_result(exact_tt)
    print_result(pruned_ordered)
    print_result(pruned_tt)

    print_comparison(exact_ordered, exact_tt)
    print_comparison(exact_ordered, pruned_ordered)
    print_comparison(exact_ordered, pruned_tt)

    # Reset to exact mode after benchmark
    minimax_module.configure_search(use_pruned_search=False, pruned_max_relocs=5)


if __name__ == "__main__":
    main()