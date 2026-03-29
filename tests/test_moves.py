import pytest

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


def straight_line_game():
    game = blank_game()

    # A deterministic 4-disc line so the token must slide to the far end.
    for pos in [(10, 10), (10, 11), (10, 12), (10, 13)]:
        game.board.set_cell(*pos, 1)

    game.tokens[1] = [(10, 10)]
    game.tokens[2] = []

    return game


def test_valid_token_slide_to_end():
    game = straight_line_game()

    moves = game.generate_token_moves(1)

    assert ((10, 10), (10, 13)) in moves
    assert game._is_valid_slide((10, 10), (10, 13))

    game.move_token((10, 10), (10, 13))

    assert (10, 13) in game.tokens[1]
    assert (10, 10) not in game.tokens[1]
    assert game.awaiting_disc_relocation is True


def test_reject_mid_path_slide():
    game = straight_line_game()

    assert not game._is_valid_slide((10, 10), (10, 12))

    with pytest.raises(Exception, match="Illegal slide move"):
        game.move_token((10, 10), (10, 12))


def test_generate_full_moves_explores_all_source_discs():
    game = GameState()

    actual = {
        (
            move["token_from"],
            move["token_to"],
            move["disc_from"],
            move["disc_to"],
        )
        for move in game.generate_full_moves(1)
    }

    expected = set()

    for token_from, token_to in game.generate_token_moves(1):
        sim = game.clone()
        sim.move_token(token_from, token_to)

        for disc_from in sim.generate_valid_source_discs():
            for disc_to in sim.generate_relocation_destinations(disc_from):
                expected.add((token_from, token_to, disc_from, disc_to))

    assert actual == expected
    assert len(actual) > 0

    # Strong regression check for Bug 10:
    # at least one full move should relocate a disc other than token_from.
    assert any(disc_from != token_from for token_from, _, disc_from, _ in actual)