from __future__ import annotations

from typing import Iterable, Sequence, Tuple

from game.game_state import GameState
from game.notation import move_to_notation

Pos = Tuple[int, int]


def fmt_pos(pos: Pos) -> str:
    return move_to_notation(pos)


def fmt_token_move(move: Tuple[Pos, Pos]) -> str:
    start, end = move
    return f"{fmt_pos(start)} -> {fmt_pos(end)}"


def fmt_full_disc_move(src: Pos, dst: Pos) -> str:
    return f"{fmt_pos(src)} -> {fmt_pos(dst)}"


def print_header(game: GameState) -> None:
    print("\n" + "=" * 60)
    if game.game_over:
        print(f"GAME OVER — Player {game.winner} wins")
    else:
        print(f"Player {game.current_player}'s turn")
        if game.awaiting_disc_relocation:
            print("Phase: relocate a disc")
        else:
            print("Phase: move a token")
    print("=" * 60)


def print_board(game: GameState) -> None:
    print_header(game)
    game.print_state()


def choose_index(prompt: str, count: int) -> int:
    while True:
        raw = input(prompt).strip()

        if raw.lower() in {"q", "quit", "exit"}:
            raise SystemExit(0)

        if not raw.isdigit():
            print("Enter a valid index number, or q to quit.")
            continue

        idx = int(raw)
        if 0 <= idx < count:
            return idx

        print(f"Index out of range. Enter a number from 0 to {count - 1}.")


def choose_from_list(title: str, items: Sequence[str]) -> int:
    if not items:
        raise ValueError(f"No options available for: {title}")

    print(title)
    for i, text in enumerate(items):
        print(f"  [{i}] {text}")
    return choose_index("Choose index: ", len(items))


def grouped_token_moves(game: GameState) -> list[Tuple[Pos, Pos]]:
    return list(game.generate_token_moves(game.current_player))


def source_discs(game: GameState) -> list[Pos]:
    return list(game.generate_valid_source_discs())


def relocation_targets(game: GameState, disc_from: Pos) -> list[Pos]:
    return list(game.generate_relocation_destinations(disc_from))


def play_turn(game: GameState) -> None:
    print_board(game)

    token_moves = grouped_token_moves(game)
    if not token_moves:
        print(f"Player {game.current_player} has no legal token moves.")
        raise SystemExit(0)

    token_idx = choose_from_list(
        "Legal token moves:",
        [fmt_token_move(m) for m in token_moves],
    )
    token_from, token_to = token_moves[token_idx]

    game.move_token(token_from, token_to)

    print("\nToken moved:", fmt_token_move((token_from, token_to)))
    print_board(game)

    sources = source_discs(game)
    if not sources:
        raise RuntimeError("No legal source discs found after token move.")

    source_idx = choose_from_list(
        "Choose a disc to pick up:",
        [fmt_pos(src) for src in sources],
    )
    disc_from = sources[source_idx]

    targets = relocation_targets(game, disc_from)
    if not targets:
        raise RuntimeError(
            f"Chosen source disc {fmt_pos(disc_from)} has no legal destinations."
        )

    target_idx = choose_from_list(
        f"Legal destinations for disc {fmt_pos(disc_from)}:",
        [fmt_pos(dst) for dst in targets],
    )
    disc_to = targets[target_idx]

    game.relocate_disc(disc_from, disc_to)

    print(
        "\nCompleted turn:",
        f"token {fmt_token_move((token_from, token_to))},",
        f"disc {fmt_full_disc_move(disc_from, disc_to)}",
    )


def main() -> None:
    game = GameState()

    print("Nonaga console UI")
    print("Enter the index number shown beside a move.")
    print("Type q at any prompt to quit.\n")

    while not game.game_over:
        try:
            play_turn(game)
        except Exception as exc:
            print(f"\nError: {exc}")
            print("Turn aborted. State is unchanged or partially updated by the engine.")
            print("Restart the script if you want a clean game.")
            raise

    print_board(game)
    print(f"Winner: Player {game.winner}")


if __name__ == "__main__":
    main()