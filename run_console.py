from game.game_state import GameState
from game.notation import move_to_notation
from ai.minimax import minimax


def format_move(move):
    return (
        f"token {move_to_notation(move['token_from'])}→{move_to_notation(move['token_to'])}, "
        f"disc {move_to_notation(move['disc_from'])}→{move_to_notation(move['disc_to'])}"
    )


def choose_index(prompt, max_index):
    while True:
        raw = input(prompt).strip()
        if raw.lower() in {"q", "quit", "exit"}:
            raise SystemExit
        if raw.isdigit():
            idx = int(raw)
            if 0 <= idx <= max_index:
                return idx
        print(f"Enter a number from 0 to {max_index}, or q to quit.")


def human_choose_full_move(state):
    token_moves = state.generate_token_moves(state.current_player)
    if not token_moves:
        raise RuntimeError("No legal token moves available.")

    print("\nLegal token moves:")
    for i, (src, dst) in enumerate(token_moves):
        print(f"[{i}] {move_to_notation(src)}→{move_to_notation(dst)}")

    token_idx = choose_index("Choose token move: ", len(token_moves) - 1)
    token_from, token_to = token_moves[token_idx]

    sim = state.clone()
    sim.current_player = state.current_player
    sim.awaiting_disc_relocation = False
    sim.move_token(token_from, token_to)

    sources = sim.generate_valid_source_discs()
    if not sources:
        raise RuntimeError("No legal source discs available after token move.")

    print("\nLegal source discs:")
    for i, src in enumerate(sources):
        print(f"[{i}] {move_to_notation(src)}")

    source_idx = choose_index("Choose source disc: ", len(sources) - 1)
    disc_from = sources[source_idx]

    destinations = sim.generate_relocation_destinations(disc_from)
    if not destinations:
        raise RuntimeError("No legal relocation destinations available.")

    print("\nLegal relocation destinations:")
    for i, dst in enumerate(destinations):
        print(f"[{i}] {move_to_notation(dst)}")

    dest_idx = choose_index("Choose relocation destination: ", len(destinations) - 1)
    disc_to = destinations[dest_idx]

    return {
        "token_from": token_from,
        "token_to": token_to,
        "disc_from": disc_from,
        "disc_to": disc_to,
    }


def ai_choose_full_move(state, depth=2):
    score, best_move = minimax(state, depth=depth, maximising=True)
    if best_move is None:
        raise RuntimeError("AI could not find a legal move.")
    return best_move, score


def apply_full_move(state, move):
    state.move_token(move["token_from"], move["token_to"])
    state.relocate_disc(move["disc_from"], move["disc_to"])


def main():
    print("Nonaga Console UI")
    print("Modes:")
    print("  1 = Human vs Human")
    print("  2 = Human vs AI")
    print("  3 = AI vs AI")
    mode = input("Choose mode: ").strip()

    if mode not in {"1", "2", "3"}:
        print("Invalid mode.")
        return

    ai_players = set()
    if mode == "2":
        side = input("Should AI play as Player 1 or Player 2? ").strip()
        if side not in {"1", "2"}:
            print("Invalid player choice.")
            return
        ai_players.add(int(side))
    elif mode == "3":
        ai_players = {1, 2}

    state = GameState()
    turn_count = 0
    max_turns = 300  # safety guard against infinite loops

    while not state.game_over:
        turn_count += 1
        if turn_count > max_turns:
            raise RuntimeError("Exceeded max_turns guard. Possible infinite loop.")

        print("\n" + "=" * 60)
        print(f"Turn {turn_count} — Player {state.current_player}")
        state.print_state()

        if state.current_player in ai_players:
            move, score = ai_choose_full_move(state, depth=2)
            print(f"AI chooses ({score}): {format_move(move)}")
        else:
            move = human_choose_full_move(state)

        apply_full_move(state, move)
        print(f"Applied: {format_move(move)}")

    print("\n" + "=" * 60)
    print(f"Game over. Winner: Player {state.winner}")
    state.print_state()


if __name__ == "__main__":
    main()