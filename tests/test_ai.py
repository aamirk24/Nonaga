from game.game_state import GameState
from ai.heuristics import evaluate_state, hex_distance, pairwise_distance_sum
from ai.minimax import minimax


def test_hex_distance_same_cell_zero():
    assert hex_distance((8, 9), (8, 9)) == 0


def test_hex_distance_is_symmetric():
    a = (8, 9)
    b = (10, 12)
    assert hex_distance(a, b) == hex_distance(b, a)


def test_pairwise_distance_sum_returns_number():
    state = GameState()
    total = pairwise_distance_sum(state.tokens[1])
    assert isinstance(total, int)
    assert total >= 0


def test_evaluate_state_returns_number():
    state = GameState()
    score = evaluate_state(state, 1)
    assert isinstance(score, (int, float))


def test_evaluate_state_is_symmetric_on_initial_position():
    state = GameState()
    score_p1 = evaluate_state(state, 1)
    score_p2 = evaluate_state(state, 2)

    # Initial position is symmetric, so these should match
    assert score_p1 == score_p2


def test_minimax_returns_score_and_move():
    state = GameState()
    score, best_move = minimax(state, depth=1, maximising=True)

    assert isinstance(score, (int, float))
    assert best_move is not None
    assert "token_from" in best_move
    assert "token_to" in best_move
    assert "disc_from" in best_move
    assert "disc_to" in best_move


def test_minimax_returns_legal_move():
    state = GameState()
    _, best_move = minimax(state, depth=1, maximising=True)

    legal_moves = state.generate_full_moves(state.current_player)
    assert best_move in legal_moves


def test_minimax_move_can_be_applied():
    state = GameState()
    _, best_move = minimax(state, depth=1, maximising=True)

    state.move_token(best_move["token_from"], best_move["token_to"])
    state.relocate_disc(best_move["disc_from"], best_move["disc_to"])

    assert state.current_player == 2 or state.game_over