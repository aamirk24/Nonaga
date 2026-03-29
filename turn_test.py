from game.game_state import GameState

base = GameState()
chosen = None

for token_from, token_to in base.generate_token_moves(1):
    g = base.clone()
    g.move_token(token_from, token_to)

    for disc_from in g.generate_valid_source_discs():
        # Smoke-test requirement: source must not just be token_from
        if disc_from == token_from:
            continue

        destinations = g.generate_relocation_destinations(disc_from)
        if destinations:
            disc_to = destinations[0]
            chosen = (g, token_from, token_to, disc_from, disc_to)
            break

    if chosen:
        break

assert chosen is not None, "No full turn found where disc_from != token_from"

g, token_from, token_to, disc_from, disc_to = chosen

print("token_from:", token_from)
print("token_to:  ", token_to)
print("disc_from: ", disc_from)
print("disc_to:   ", disc_to)

g.relocate_disc(disc_from, disc_to)

print("current_player:", g.current_player)
print("awaiting_disc_relocation:", g.awaiting_disc_relocation)
print("game_over:", g.game_over)

assert g.current_player == 2
assert g.awaiting_disc_relocation is False

print("Smoke test passed.")