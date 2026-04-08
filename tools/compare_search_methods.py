import os
import sys
from time import perf_counter
import csv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import (
    minimax,
    alphabeta_ordered_with_stats,
    iterative_deepening,
)
from game.notation import move_to_notation


def format_move(move):
    if move is None:
        return "None"
    return (
        f"{move_to_notation(move['token_from'])}->{move_to_notation(move['token_to'])}, "
        f"disc {move_to_notation(move['disc_from'])}->{move_to_notation(move['disc_to'])}"
    )


def apply_full_move(state, move):
    state.move_token(move["token_from"], move["token_to"])
    state.relocate_disc(move["disc_from"], move["disc_to"])


def build_position(setup_plies):
    """
    Build a fixed legal position by letting the current deterministic search
    play a few shallow setup plies from the initial state.
    """
    state = GameState()

    for _ in range(setup_plies):
        if state.game_over:
            break

        _, move = minimax(state, depth=1, maximising=True)
        if move is None:
            break

        apply_full_move(state, move)

    return state


def benchmark_fixed_depth(state, depth):
    test_state = state.clone()

    t0 = perf_counter()
    score, best_move, stats = alphabeta_ordered_with_stats(
        test_state,
        depth=depth,
        maximising=True
    )
    t1 = perf_counter()

    return {
        "method": f"Alpha-beta ordered (depth {depth})",
        "time_budget_sec": "",
        "actual_time_ms": (t1 - t0) * 1000,
        "deepest_completed_depth": depth,
        "nodes_evaluated": stats["nodes_evaluated"],
        "score": score,
        "best_move": format_move(best_move),
        "timed_out": False,
    }


def benchmark_iterative(state, time_budget_sec):
    test_state = state.clone()

    score, best_move, stats = iterative_deepening(
        test_state,
        time_budget_sec=time_budget_sec,
        maximising=True,
        use_ordering=True
    )

    return {
        "method": "Iterative deepening (AB ordered)",
        "time_budget_sec": time_budget_sec,
        "actual_time_ms": stats["time_ms"],
        "deepest_completed_depth": stats["deepest_completed_depth"],
        "nodes_evaluated": stats["nodes_evaluated"],
        "score": score,
        "best_move": format_move(best_move),
        "timed_out": stats["timed_out"],
    }


def main():
    # Positions to test
    # 0 = initial position
    # 2 = early midgame
    # 4 = later position
    setup_positions = [0, 2, 3]

    fixed_depth = 2
    time_budget_sec = 2.0

    rows = []

    print("Comparing fixed-depth search vs iterative deepening\n")

    for setup_plies in setup_positions:
        state = build_position(setup_plies)

        root_moves = len(state.generate_full_moves(state.current_player))

        print(f"Position built after {setup_plies} setup plies")
        print(f"  Current player: {state.current_player}")
        print(f"  Root legal full moves: {root_moves}")
        print(f"  P1 tokens: {state.tokens[1]}")
        print(f"  P2 tokens: {state.tokens[2]}")
        print()

        fixed_row = benchmark_fixed_depth(state, fixed_depth)
        iter_row = benchmark_iterative(state, time_budget_sec)

        fixed_row.update({
            "position_label": f"Setup {setup_plies}",
            "setup_plies": setup_plies,
            "root_player": state.current_player,
            "root_legal_full_moves": root_moves,
        })

        iter_row.update({
            "position_label": f"Setup {setup_plies}",
            "setup_plies": setup_plies,
            "root_player": state.current_player,
            "root_legal_full_moves": root_moves,
        })

        rows.append(fixed_row)
        rows.append(iter_row)

        print(f"  {fixed_row['method']}")
        print(f"    time (ms): {fixed_row['actual_time_ms']:.2f}")
        print(f"    nodes:     {fixed_row['nodes_evaluated']}")
        print(f"    score:     {fixed_row['score']}")
        print(f"    best move: {fixed_row['best_move']}")
        print()

        print(f"  {iter_row['method']}")
        print(f"    budget (s): {iter_row['time_budget_sec']}")
        print(f"    time (ms):  {iter_row['actual_time_ms']:.2f}")
        print(f"    deepest:    {iter_row['deepest_completed_depth']}")
        print(f"    nodes:      {iter_row['nodes_evaluated']}")
        print(f"    score:      {iter_row['score']}")
        print(f"    best move:  {iter_row['best_move']}")
        print(f"    timed out:  {iter_row['timed_out']}")
        print("-" * 72)

    # Save CSV for your dissertation table
    output_path = os.path.join(os.path.dirname(__file__), "search_comparison.csv")
    fieldnames = [
        "position_label",
        "setup_plies",
        "root_player",
        "root_legal_full_moves",
        "method",
        "time_budget_sec",
        "actual_time_ms",
        "deepest_completed_depth",
        "nodes_evaluated",
        "score",
        "best_move",
        "timed_out",
    ]

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved comparison CSV to: {output_path}")


if __name__ == "__main__":
    main()