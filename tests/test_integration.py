import copy
import pytest

# Adjust these imports if your module paths differ
import server.app as server_app
from game.game_state import GameState


@pytest.fixture
def client():
    server_app.app.config["TESTING"] = True
    with server_app.app.test_client() as client:
        yield client


def normalize_tokens(tokens_dict):
    """
    JSON returns string keys and list positions.
    Convert to {1: [(r,c), ...], 2: [(r,c), ...]} with sorted tuples.
    """
    return {
        1: sorted(tuple(pos) for pos in tokens_dict["1"]),
        2: sorted(tuple(pos) for pos in tokens_dict["2"]),
    }


def normalize_board(board):
    return [list(row) for row in board]


def assert_state_matches_shadow(api_state, shadow):
    assert api_state["current_player"] == shadow.current_player
    assert api_state["game_over"] == shadow.game_over
    assert api_state["winner"] == shadow.winner

    assert normalize_tokens(api_state["tokens"]) == {
        1: sorted(tuple(p) for p in shadow.tokens[1]),
        2: sorted(tuple(p) for p in shadow.tokens[2]),
    }

    assert normalize_board(api_state["board"]) == shadow.board.grid.tolist()


def choose_deterministic_full_move(shadow, turn_index):
    """
    Pick a deterministic legal full move from the shadow engine.
    Using turn_index keeps the test from always selecting the very first move.
    """
    full_moves = shadow.generate_full_moves(shadow.current_player)
    assert len(full_moves) > 0, "No legal full moves found."

    return full_moves[turn_index % len(full_moves)]


def test_series_of_turns_via_api_matches_engine(client):
    # Start from a clean server state
    res = client.post("/reset")
    assert res.status_code == 200
    api_state = res.get_json()

    # Independent shadow engine
    shadow = GameState()

    # Initial state must match
    assert_state_matches_shadow(api_state, shadow)

    # Simulate multiple full turns end-to-end
    num_turns = 6

    for turn_index in range(num_turns):
        move = choose_deterministic_full_move(shadow, turn_index)

        token_from = move["token_from"]
        token_to = move["token_to"]
        disc_from = move["disc_from"]
        disc_to = move["disc_to"]

        player_before = shadow.current_player

        # --------------------------------------------------
        # Phase 1: token move through API
        # --------------------------------------------------
        res = client.post("/move", json={
            "token_from": list(token_from),
            "token_to": list(token_to),
        })
        assert res.status_code == 200, res.get_json()

        api_after_token = res.get_json()

        # Mirror the same phase in the shadow engine
        shadow.move_token(token_from, token_to)

        # After token move, same player should still be active
        assert shadow.current_player == player_before
        assert shadow.awaiting_disc_relocation is True

        # API state should match shadow exactly after token move
        assert_state_matches_shadow(api_after_token, shadow)

        # Token must already be at the new position
        shadow_tokens = shadow.tokens[player_before]
        assert token_to in shadow_tokens
        assert token_from not in shadow_tokens

        # --------------------------------------------------
        # Phase 2: complete relocation through API
        # --------------------------------------------------
        res = client.post("/move", json={
            "token_from": list(token_from),
            "token_to": list(token_to),
            "disc_from": list(disc_from),
            "disc_to": list(disc_to),
        })
        assert res.status_code == 200, res.get_json()

        api_after_full_turn = res.get_json()

        # Mirror relocation in shadow engine
        shadow.relocate_disc(disc_from, disc_to)

        # API state should match shadow exactly after full turn
        assert_state_matches_shadow(api_after_full_turn, shadow)

        # If game is not over, turn must pass to the other player
        if not shadow.game_over:
            expected_next = 2 if player_before == 1 else 1
            assert shadow.current_player == expected_next

        # Strong position checks:
        # - moved token stays at token_to
        # - relocated disc removed from disc_from
        # - relocated disc now exists at disc_to
        token_owner = player_before
        if not shadow.game_over or shadow.winner == token_owner:
            assert token_to in shadow.tokens[token_owner]

        assert shadow.board.has_disc(*disc_to)
        assert not shadow.board.has_disc(*disc_from)

    # Final state sanity
    res = client.get("/state")
    assert res.status_code == 200
    final_api_state = res.get_json()
    assert_state_matches_shadow(final_api_state, shadow)