import pytest

from server import socketio_events
from server.app import app, socketio


def event_payload(events, name):
    matches = [event for event in events if event["name"] == name]
    assert matches, f"Expected {name!r}; received {[event['name'] for event in events]}"
    return matches[-1]["args"][0]


@pytest.fixture
def socket_clients():
    clients = []

    def connect():
        client = socketio.test_client(app)
        assert client.is_connected()
        clients.append(client)
        return client

    yield connect

    for client in clients:
        if client.is_connected():
            client.disconnect()

    for code in list(socketio_events._rooms):
        socketio_events._cleanup_room(socketio, code)

    socketio_events._rooms.clear()
    socketio_events._sid_to_room.clear()


def create_room(client):
    client.emit("create_room")
    return event_payload(client.get_received(), "room_created")


def start_room(socket_clients):
    player_one = socket_clients()
    created = create_room(player_one)

    player_two = socket_clients()
    player_two.emit("join_room_request", {"room_id": created["room_id"]})

    player_one_events = player_one.get_received()
    player_two_events = player_two.get_received()

    return (
        player_one,
        player_two,
        created,
        event_payload(player_one_events, "game_start"),
        event_payload(player_two_events, "game_start"),
        event_payload(player_one_events, "legal_token_moves"),
    )


def test_room_creation_returns_secure_room_and_reconnect_tokens(
    socket_clients, monkeypatch
):
    monkeypatch.setattr(socketio_events.secrets, "choice", lambda _: "7")
    client = socket_clients()

    created = create_room(client)

    assert created["player_number"] == 1
    assert created["room_id"] == "7777"
    assert len(created["reconnect_token"]) >= 24
    assert created["room_id"] in socketio_events._rooms


def test_second_player_joins_and_both_receive_distinct_tokens(socket_clients):
    _, _, created, player_one_start, player_two_start, legal_moves = start_room(
        socket_clients
    )

    assert player_one_start["player_number"] == 1
    assert player_two_start["player_number"] == 2
    assert player_one_start["room_id"] == created["room_id"]
    assert player_two_start["room_id"] == created["room_id"]
    assert player_one_start["reconnect_token"] != player_two_start["reconnect_token"]
    assert player_one_start["state"]["current_player"] == 1
    assert legal_moves["moves"]


def test_server_rejects_move_from_wrong_player(socket_clients):
    _, player_two, _, _, _, _ = start_room(socket_clients)

    player_two.emit(
        "online_move",
        {"token_from": [8, 11], "token_to": [8, 10]},
    )
    error = event_payload(player_two.get_received(), "room_error")

    assert error["error"] == "It is not your turn."


def test_player_can_reconnect_with_valid_token(socket_clients):
    player_one, player_two, created, player_one_start, _, _ = start_room(
        socket_clients
    )
    reconnect_token = player_one_start["reconnect_token"]

    player_one.disconnect()
    event_payload(player_two.get_received(), "opponent_disconnected")

    reconnected = socket_clients()
    reconnected.emit(
        "online_reconnect",
        {
            "room_id": created["room_id"],
            "reconnect_token": reconnect_token,
        },
    )
    success = event_payload(reconnected.get_received(), "reconnect_success")

    assert success["player_number"] == 1
    assert success["room_id"] == created["room_id"]
    assert success["reconnect_token"] == reconnect_token


def test_server_applies_complete_online_turn(socket_clients):
    player_one, player_two, _, _, _, legal_token_moves = start_room(socket_clients)

    token_move = legal_token_moves["moves"][0]
    player_one.emit(
        "online_move",
        {
            "token_from": token_move["from"],
            "token_to": token_move["to"],
        },
    )

    player_one_events = player_one.get_received()
    event_payload(player_one_events, "state_update")
    legal_sources = event_payload(player_one_events, "legal_disc_sources")["sources"]
    player_two.get_received()

    disc_from = legal_sources[0]
    player_one.emit(
        "online_get_disc_destinations",
        {"from_r": disc_from[0], "from_c": disc_from[1]},
    )
    destinations = event_payload(
        player_one.get_received(), "legal_disc_destinations"
    )["destinations"]

    player_one.emit(
        "online_move",
        {"disc_from": disc_from, "disc_to": destinations[0]},
    )

    final_state = event_payload(player_one.get_received(), "state_update")["state"]
    player_two_events = player_two.get_received()
    player_two_state = event_payload(player_two_events, "state_update")["state"]
    next_legal_moves = event_payload(player_two_events, "legal_token_moves")["moves"]

    assert final_state == player_two_state
    assert final_state["current_player"] == 2
    assert len(final_state["move_log"]) == 1
    assert next_legal_moves


def test_non_host_cannot_reset_online_game(socket_clients):
    _, player_two, created, _, _, _ = start_room(socket_clients)
    original_game = socketio_events._rooms[created["room_id"]]["game"]

    player_two.emit("online_reset", {"room_id": created["room_id"]})
    error = event_payload(player_two.get_received(), "room_error")

    assert error["error"] == "Only the room host may start a new game."
    assert socketio_events._rooms[created["room_id"]]["game"] is original_game


def test_room_host_can_reset_online_game(socket_clients):
    player_one, player_two, created, _, _, _ = start_room(socket_clients)
    original_game = socketio_events._rooms[created["room_id"]]["game"]

    player_one.emit("online_reset", {"room_id": created["room_id"]})

    player_one_state = event_payload(player_one.get_received(), "state_update")["state"]
    player_two_state = event_payload(player_two.get_received(), "state_update")["state"]

    assert player_one_state == player_two_state
    assert player_one_state["current_player"] == 1
    assert socketio_events._rooms[created["room_id"]]["game"] is not original_game


def test_online_rooms_keep_game_state_and_events_isolated(socket_clients):
    room_a_p1, room_a_p2, room_a, _, _, room_a_moves = start_room(socket_clients)
    room_b_p1, room_b_p2, room_b, _, _, _ = start_room(socket_clients)

    room_b_game = socketio_events._rooms[room_b["room_id"]]["game"]
    room_b_state_before = room_b_game.to_dict()
    token_move = room_a_moves["moves"][0]

    room_a_p1.emit(
        "online_move",
        {
            "token_from": token_move["from"],
            "token_to": token_move["to"],
        },
    )

    event_payload(room_a_p1.get_received(), "state_update")
    event_payload(room_a_p2.get_received(), "state_update")

    assert room_a["room_id"] != room_b["room_id"]
    assert socketio_events._rooms[room_b["room_id"]]["game"] is room_b_game
    assert room_b_game.to_dict() == room_b_state_before
    assert room_b_p1.get_received() == []
    assert room_b_p2.get_received() == []
