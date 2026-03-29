from game.board import Board
from game.connectivity import is_board_connected
from game.game_state import GameState


def blank_board():
    b = Board()
    for r in range(b.height()):
        for c in range(b.width()):
            if b.is_valid_position(r, c):
                b.set_cell(r, c, 0)
    return b


def test_full_initial_board_connected():
    game = GameState()
    assert is_board_connected(game.board)


def test_empty_board_is_trivially_connected():
    b = blank_board()
    assert is_board_connected(b)


def test_split_board_not_connected():
    b = blank_board()

    # Cluster 1
    b.set_cell(10, 10, 1)
    b.set_cell(10, 11, 1)

    # Separate cluster 2
    b.set_cell(15, 15, 1)

    assert not is_board_connected(b)


def test_bridge_removal_splits_board():
    b = blank_board()

    # A - B - C
    b.set_cell(10, 9, 1)
    b.set_cell(10, 10, 1)
    b.set_cell(10, 11, 1)

    assert is_board_connected(b)

    b.remove_disc(10, 10)

    assert not is_board_connected(b)