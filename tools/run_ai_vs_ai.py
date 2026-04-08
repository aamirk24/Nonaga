import os
import sys
from collections import Counter
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from game.game_state import GameState
from ai.minimax import minimax
from game.notation import move_to_notation


def format_move(move):
    return (
        f"token {move_to_notation(move['token_from'])}→{move_to_notation(move['token_to'])}, "
        f"disc {move_to_notation(move['disc_from'])}→{move_to_notation(move['disc_to'])}"
    )


def play_ai_game(game_number, depth=2, max_turns=300, verbose=False):
    state = GameState()
    history = []

    for turn in range(1, max_turns + 1):
        if state.game_over:
            break

        t0 = perf_counter()
        score, best_move = minimax(state, depth=depth, maximising=True)
        t1 = perf_counter()
        move_ms = (t1 - t0) * 1000

        if best_move is None:
            raise RuntimeError(
                f"Game {game_number}: minimax returned no move on turn {turn} "
                f"for player {state.current_player}."
            )

        history.append((turn, state.current_player, best_move, score, move_ms))

        state.move_token(best_move["token_from"], best_move["token_to"])
        state.relocate_disc(best_move["disc_from"], best_move["disc_to"])

        if verbose:
            print(
                f"[Game {game_number} | Turn {turn}] "
                f"P{history[-1][1]} score={score}: {format_move(best_move)} "
                f"({move_ms:.2f} ms)"
            )

    if not state.game_over:
        raise RuntimeError(
            f"Game {game_number}: exceeded max_turns={max_turns}. "
            "Possible infinite loop or non-progressing move generation."
        )

    if state.winner not in {1, 2}:
        raise RuntimeError(
            f"Game {game_number}: finished without a valid winner."
        )

    if verbose:
        print("\nFinal tokens:")
        print("P1:", state.tokens[1])
        print("P2:", state.tokens[2])
        print("Winner:", state.winner)
        state.print_state()

    avg_move_ms = sum(x[4] for x in history) / len(history)

    return state.winner, len(history), avg_move_ms, history


def main():
    num_games = 1
    results = Counter()
    all_turns = []
    all_move_times = []

    print(f"Running {num_games} AI vs AI games...\n")

    for game_number in range(1, num_games + 1):
        try:
            winner, turns, avg_move_ms, _history = play_ai_game(
                game_number=game_number,
                depth=1,
                max_turns=300,
                verbose=True
            )
            results[winner] += 1
            print(
                f"Game {game_number:02d}: winner = Player {winner}, "
                f"turns = {turns}, avg move time = {avg_move_ms:.2f} ms"
            )
            all_turns.append(turns)
            all_move_times.append(avg_move_ms)
        except Exception as e:
            print(f"Game {game_number:02d}: FAILED")
            print(str(e))
            raise

    print("\nAll games completed successfully.")
    print(f"Player 1 wins: {results[1]}")
    print(f"Player 2 wins: {results[2]}")
    print(f"Total games: {results[1] + results[2]}")
    print(f"Average game length: {sum(all_turns) / len(all_turns):.2f} turns")
    print(f"Average move time: {sum(all_move_times) / len(all_move_times):.2f} ms")


if __name__ == "__main__":
    main()