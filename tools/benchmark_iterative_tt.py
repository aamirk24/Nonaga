import os
import sys
from time import perf_counter
import csv

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import minimax, iterative_deepening
from game.notation import move_to_notation


def apply_full_move(state, move):
    state.move_token(move["token_from"], move["token_to"])
    state.relocate_disc(move["disc_from"], move["disc_to"])


def format_move(move):
    if move is None:
        return "None"
    return (
        f"{move_to_notation(move['token_from'])}->{move_to_notation(move['token_to'])}, "
        f"disc {move_to_notation(move['disc_from'])}->{move_to_notation(move['disc_to'])}"
    )


def build_position(setup_plies):
    """
    Build a fixed legal position by letting the deterministic depth-1 AI
    play a few setup plies from the initial position.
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


def run_iterative(state, time_budget_sec, use_tt):
    test_state = state.clone()

    t0 = perf_counter()
    score, best_move, stats = iterative_deepening(
        test_state,
        time_budget_sec=time_budget_sec,
        maximising=True,
        use_ordering=True,
        use_transposition_table=use_tt
    )
    t1 = perf_counter()

    return {
        "method": "Iterative deepening + ordering + TT" if use_tt else "Iterative deepening + ordering",
        "time_budget_sec": time_budget_sec,
        "actual_time_ms": (t1 - t0) * 1000,
        "deepest_completed_depth": stats["deepest_completed_depth"],
        "nodes_evaluated": stats["nodes_evaluated"],
        "score": score,
        "best_move": format_move(best_move),
        "timed_out": stats["timed_out"],
        "tt_hits": stats.get("tt_hits", 0),
        "tt_stores": stats.get("tt_stores", 0),
        "tt_size": stats.get("tt_size", 0),
    }


def main():
    setup_positions = [0, 2, 3]
    time_budget_sec = 2.0

    rows = []

    print("Benchmarking iterative deepening with and without shared TT\n")

    for setup_plies in setup_positions:
        state = build_position(setup_plies)
        root_moves = len(state.generate_full_moves(state.current_player))

        print(f"Position built after {setup_plies} setup plies")
        print(f"  Current player: {state.current_player}")
        print(f"  Root legal full moves: {root_moves}")
        print(f"  P1 tokens: {state.tokens[1]}")
        print(f"  P2 tokens: {state.tokens[2]}")
        print()

        no_tt = run_iterative(state, time_budget_sec, use_tt=False)
        with_tt = run_iterative(state, time_budget_sec, use_tt=True)

        no_tt.update({
            "position_label": f"Setup {setup_plies}",
            "setup_plies": setup_plies,
            "root_player": state.current_player,
            "root_legal_full_moves": root_moves,
        })

        with_tt.update({
            "position_label": f"Setup {setup_plies}",
            "setup_plies": setup_plies,
            "root_player": state.current_player,
            "root_legal_full_moves": root_moves,
        })

        rows.append(no_tt)
        rows.append(with_tt)

        node_reduction_pct = 0.0
        if no_tt["nodes_evaluated"] > 0:
            node_reduction_pct = 100.0 * (
                no_tt["nodes_evaluated"] - with_tt["nodes_evaluated"]
            ) / no_tt["nodes_evaluated"]

        print(f"  {no_tt['method']}")
        print(f"    budget (s): {no_tt['time_budget_sec']}")
        print(f"    time (ms):  {no_tt['actual_time_ms']:.2f}")
        print(f"    deepest:    {no_tt['deepest_completed_depth']}")
        print(f"    nodes:      {no_tt['nodes_evaluated']}")
        print(f"    score:      {no_tt['score']}")
        print(f"    best move:  {no_tt['best_move']}")
        print(f"    timed out:  {no_tt['timed_out']}")
        print()

        print(f"  {with_tt['method']}")
        print(f"    budget (s): {with_tt['time_budget_sec']}")
        print(f"    time (ms):  {with_tt['actual_time_ms']:.2f}")
        print(f"    deepest:    {with_tt['deepest_completed_depth']}")
        print(f"    nodes:      {with_tt['nodes_evaluated']}")
        print(f"    score:      {with_tt['score']}")
        print(f"    best move:  {with_tt['best_move']}")
        print(f"    timed out:  {with_tt['timed_out']}")
        print(f"    tt hits:    {with_tt['tt_hits']}")
        print(f"    tt stores:  {with_tt['tt_stores']}")
        print(f"    tt size:    {with_tt['tt_size']}")
        print()

        print(f"  Node reduction with TT: {node_reduction_pct:.2f}%")
        print("-" * 72)

    output_path = os.path.join(os.path.dirname(__file__), "iterative_tt_comparison.csv")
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
        "tt_hits",
        "tt_stores",
        "tt_size",
    ]

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved CSV to: {output_path}")


if __name__ == "__main__":
    main()