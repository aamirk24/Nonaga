import pytest

from game.board import neighbours
from game.connectivity import is_board_connected
from game.game_state import GameState


def blank_game():
    game = GameState()

    for r in range(game.board.height()):
        for c in range(game.board.width()):
            if game.board.is_valid_position(r, c):
                game.board.set_cell(r, c, 0)

    game.tokens = {1: [], 2: []}
    game.current_player = 1
    game.awaiting_disc_relocation = False
    game.game_over = False
    game.winner = None
    game.board.last_moved_disc = None

    return game


def test_slide_out_rule_one_empty_fails():
    game = blank_game()
    centre = (10, 10)

    game.board.set_cell(*centre, 1)
    ring = neighbours(game.board, *centre)

    for pos in ring:
        game.board.set_cell(*pos, 1)

    # Leave exactly one empty neighbour
    game.board.set_cell(*ring[0], 0)

    assert game._can_slide_out(*centre) is False


def test_slide_out_rule_two_consecutive_empties_pass():
    game = blank_game()
    centre = (10, 10)

    game.board.set_cell(*centre, 1)
    ring = neighbours(game.board, *centre)

    for pos in ring:
        game.board.set_cell(*pos, 1)

    # Two consecutive gaps
    game.board.set_cell(*ring[0], 0)
    game.board.set_cell(*ring[1], 0)

    assert game._can_slide_out(*centre) is True


def test_connectivity_enforced_on_source_removal():
    game = blank_game()
    game.awaiting_disc_relocation = True

    # A - B - C ; middle disc is a bridge
    for pos in [(10, 9), (10, 10), (10, 11)]:
        game.board.set_cell(*pos, 1)

    assert is_board_connected(game.board)

    with pytest.raises(Exception, match="split"):
        game.relocate_disc((10, 10), (9, 10))


def test_generate_valid_source_discs_returns_only_legal_sources():
    game = blank_game()

    # Connected T-shape
    for pos in [(10, 9), (10, 10), (10, 11), (11, 10)]:
        game.board.set_cell(*pos, 1)

    # Exclusions:
    # - token on (10, 9)
    # - bridge disc at (10, 10)
    # - protected disc at (10, 11)
    # Remaining legal source should be (11, 10)
    game.tokens = {1: [(10, 9)], 2: []}
    game.board.last_moved_disc = (10, 11)

    sources = set(game.generate_valid_source_discs())

    assert (10, 9) not in sources          # token on source
    assert (10, 10) not in sources         # removing it splits the board
    assert (10, 11) not in sources         # protected last moved disc
    assert (11, 10) in sources             # legal free edge disc

    for source in sources:
        r, c = source

        assert game.board.has_disc(r, c)
        assert source not in game.tokens[1]
        assert source not in game.tokens[2]
        assert source != game.board.last_moved_disc
        assert game._can_slide_out(r, c)

        game.board.set_cell(r, c, 0)
        connected = is_board_connected(game.board)
        game.board.set_cell(r, c, 1)

        assert connected


def test_full_relocation_turn_with_engine_generated_source_and_destination():
    game = GameState()

    token_from, token_to = game.generate_token_moves(1)[0]
    game.move_token(token_from, token_to)

    disc_from = None
    disc_to = None

    for source in game.generate_valid_source_discs():
        dests = game.generate_relocation_destinations(source)
        if dests:
            disc_from = source
            disc_to = dests[0]
            break

    assert disc_from is not None
    assert disc_to is not None

    game.relocate_disc(disc_from, disc_to)

    assert game.awaiting_disc_relocation is False
    assert game.current_player == 2