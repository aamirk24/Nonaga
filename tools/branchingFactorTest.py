from collections import Counter
from game.game_state import GameState

def verify_initial_branching(player: int = 1) -> None:
    state = GameState()

    print("Initial tokens:")
    print("P1:", state.tokens[1])
    print("P2:", state.tokens[2])
    print()

    token_moves = state.generate_token_moves(player)
    print(f"Legal token moves for Player {player}: {len(token_moves)}")
    for i, (token_from, token_to) in enumerate(token_moves, start=1):
        print(f"  {i}. {token_from} -> {token_to}")
    print()

    manual_total = 0

    for i, (token_from, token_to) in enumerate(token_moves, start=1):
        sim = state.clone()
        sim.current_player = player
        sim.awaiting_disc_relocation = False
        sim.move_token(token_from, token_to)

        sources = sim.generate_valid_source_discs()
        print(f"After token move {i}: {token_from} -> {token_to}")
        print(f"  Valid source discs: {len(sources)}")

        dest_count_counter = Counter()
        subtotal = 0

        for src in sources:
            dests = sim.generate_relocation_destinations(src)
            dest_count = len(dests)
            dest_count_counter[dest_count] += 1
            subtotal += dest_count

            print(f"    Source {src}: {dest_count} destinations -> {dests}")

        print(f"  Destination-count distribution: {dict(dest_count_counter)}")
        print(f"  Full turns contributed by this token move: {subtotal}")
        print()

        manual_total += subtotal

    engine_total = len(state.generate_full_moves(player))

    print("========================================")
    print(f"Manual total full-turn branching factor: {manual_total}")
    print(f"Engine generate_full_moves total:       {engine_total}")
    print("========================================")

    if manual_total != engine_total:
        print("WARNING: manual total and engine total do not match.")
    else:
        print("OK: manual total matches engine total.")

if __name__ == "__main__":
    verify_initial_branching()