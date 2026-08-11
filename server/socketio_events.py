"""
Room-based SocketIO event handlers for Nonaga online multiplayer.
"""

import string
import threading
import secrets

from flask import request
from flask_socketio import emit, join_room as sio_join_room

from game.game_state import GameState
from game.notation import move_to_notation

_rooms = {}
_sid_to_room = {}
DISCONNECT_TIMEOUT = 60


def _generate_code():
    while True:
        code = "".join(secrets.choice(string.digits) for _ in range(4))
        if code not in _rooms:
            return code


def _generate_reconnect_token():
    return secrets.token_urlsafe(24)


def _serialize(room):
    d = room["game"].to_dict()
    d["move_log"] = room["move_log"]
    return d


def _fmt_move(player, tf, tt, df=None, dt=None):
    tp = f"{move_to_notation(tf)}→{move_to_notation(tt)}"
    if df is None or dt is None:
        return f"P{player}: {tp}"
    return f"P{player}: {tp}, disc {move_to_notation(df)}→{move_to_notation(dt)}"


def _require_pos(data, key):
    if key not in data:
        raise ValueError(f"Missing '{key}'.")
    value = data[key]
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"'{key}' must be a 2-item position [row, col].")
    try:
        return (int(value[0]), int(value[1]))
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must contain integers.")


def _player_from_token(room, reconnect_token):
    for player_num, token in room["player_tokens"].items():
        if token == reconnect_token:
            return player_num
    return None


def _cleanup_room(socketio, code):
    room = _rooms.get(code)
    if not room:
        return

    for timer in room["disconnect_timers"].values():
        timer.cancel()

    for sid in list(room["sid_to_player"].keys()):
        try:
            socketio.server.leave_room(sid, code)
        except Exception:
            pass
        _sid_to_room.pop(sid, None)

    _rooms.pop(code, None)


def register_events(socketio):

    def push_legal_token_moves(room, target_sid):
        game = room["game"]
        moves = game.generate_token_moves(game.current_player)
        payload = [{"from": list(a), "to": list(b)} for a, b in moves]
        socketio.emit("legal_token_moves", {"moves": payload}, to=target_sid)

    def push_legal_disc_sources(room, target_sid):
        sources = room["game"].generate_valid_source_discs()
        socketio.emit(
            "legal_disc_sources",
            {"sources": [list(s) for s in sources]},
            to=target_sid,
        )

    def start_forfeit_timer(code, disconnected_sid, player_num):
        def forfeit():
            if code not in _rooms:
                return

            room = _rooms[code]

            if room["player_to_sid"].get(player_num) != disconnected_sid:
                return

            remaining = 2 if player_num == 1 else 1

            socketio.emit(
                "game_over_disconnect",
                {
                    "winner": remaining,
                    "message": f"Player {player_num} did not reconnect. Player {remaining} wins!",
                },
                room=code,
            )

            _cleanup_room(socketio, code)

        timer = threading.Timer(DISCONNECT_TIMEOUT, forfeit)
        timer.daemon = True
        return timer

    @socketio.on("connect")
    def on_connect():
        pass

    @socketio.on("disconnect")
    def on_disconnect():
        sid = request.sid
        code = _sid_to_room.get(sid)
        if not code or code not in _rooms:
            return

        room = _rooms[code]
        player_num = room["sid_to_player"].get(sid)
        if player_num is None:
            return

        old = room["disconnect_timers"].pop(player_num, None)
        if old:
            old.cancel()

        socketio.emit(
            "opponent_disconnected",
            {
                "message": f"Player {player_num} disconnected. {DISCONNECT_TIMEOUT}s to reconnect.",
                "countdown": DISCONNECT_TIMEOUT,
            },
            room=code,
        )

        timer = start_forfeit_timer(code, sid, player_num)
        room["disconnect_timers"][player_num] = timer
        timer.start()

    @socketio.on("create_room")
    def on_create_room():
        sid = request.sid
        code = _generate_code()
        reconnect_token = _generate_reconnect_token()

        _rooms[code] = {
            "code": code,
            "game": GameState(),
            "move_log": [],
            "pending_turn": None,
            "sid_to_player": {sid: 1},
            "player_to_sid": {1: sid, 2: None},
            "player_tokens": {1: reconnect_token, 2: None},
            "started": False,
            "disconnect_timers": {},
        }

        _sid_to_room[sid] = code
        sio_join_room(code)

        emit(
            "room_created",
            {
                "room_id": code,
                "player_number": 1,
                "reconnect_token": reconnect_token,
            },
        )

    @socketio.on("join_room_request")
    def on_join_room(data):
        sid = request.sid
        code = str(data.get("room_id", "")).strip()

        if code not in _rooms:
            emit("room_error", {"error": f'Room "{code}" does not exist.'})
            return

        room = _rooms[code]

        if room["started"]:
            emit("room_error", {"error": "Game already in progress."})
            return

        if len(room["sid_to_player"]) >= 2:
            emit("room_error", {"error": "Room is full."})
            return

        reconnect_token = _generate_reconnect_token()

        room["sid_to_player"][sid] = 2
        room["player_to_sid"][2] = sid
        room["player_tokens"][2] = reconnect_token
        room["started"] = True

        _sid_to_room[sid] = code
        sio_join_room(code)

        state = _serialize(room)

        socketio.emit(
            "game_start",
            {
                "state": state,
                "player_number": 1,
                "room_id": code,
                "reconnect_token": room["player_tokens"][1],
            },
            to=room["player_to_sid"][1],
        )

        emit(
            "game_start",
            {
                "state": state,
                "player_number": 2,
                "room_id": code,
                "reconnect_token": reconnect_token,
            },
        )

        push_legal_token_moves(room, room["player_to_sid"][1])

    @socketio.on("online_reconnect")
    def on_reconnect(data):
        sid = request.sid
        code = str(data.get("room_id", "")).strip()
        reconnect_token = str(data.get("reconnect_token", "")).strip()

        if code not in _rooms:
            emit("room_error", {"error": "Cannot reconnect: room not found."})
            return

        room = _rooms[code]
        player_num = _player_from_token(room, reconnect_token)

        if player_num not in (1, 2):
            emit("room_error", {"error": "Reconnect token is invalid."})
            return

        old_sid = room["player_to_sid"].get(player_num)

        timer = room["disconnect_timers"].pop(player_num, None)
        if timer:
            timer.cancel()

        if old_sid and old_sid in room["sid_to_player"]:
            del room["sid_to_player"][old_sid]
            _sid_to_room.pop(old_sid, None)

        room["sid_to_player"][sid] = player_num
        room["player_to_sid"][player_num] = sid
        _sid_to_room[sid] = code
        sio_join_room(code)

        if not room["started"]:
            emit(
                "reconnect_waiting",
                {
                    "room_id": code,
                    "player_number": player_num,
                    "reconnect_token": reconnect_token,
                },
            )
            return

        state = _serialize(room)

        emit(
            "reconnect_success",
            {
                "state": state,
                "player_number": player_num,
                "room_id": code,
                "reconnect_token": reconnect_token,
            },
        )

        opp_num = 2 if player_num == 1 else 1
        opp_sid = room["player_to_sid"].get(opp_num)
        if opp_sid:
            socketio.emit(
                "opponent_reconnected",
                {"message": f"Player {player_num} has reconnected."},
                to=opp_sid,
            )

        game = room["game"]
        if not game.game_over:
            if game.awaiting_disc_relocation and game.current_player == player_num:
                push_legal_disc_sources(room, sid)
            elif game.current_player == player_num:
                push_legal_token_moves(room, sid)

    @socketio.on("online_move")
    def on_move(data):
        sid = request.sid
        code = _sid_to_room.get(sid)
        if not code or code not in _rooms:
            emit("room_error", {"error": "Not in a room."})
            return

        room = _rooms[code]
        game = room["game"]
        player_num = room["sid_to_player"].get(sid)

        if player_num is None:
            emit("room_error", {"error": "You are not a player in this room."})
            return

        if game.game_over:
            emit("room_error", {"error": "Game is already over."})
            return

        if player_num != game.current_player:
            emit("room_error", {"error": "It is not your turn."})
            return

        has_disc_from = "disc_from" in data
        has_disc_to = "disc_to" in data

        if has_disc_from != has_disc_to:
            emit("room_error", {"error": "Provide both disc_from and disc_to, or neither."})
            return

        try:
            if not has_disc_from and not has_disc_to:
                token_from = _require_pos(data, "token_from")
                token_to = _require_pos(data, "token_to")

                if game.awaiting_disc_relocation:
                    emit("room_error", {"error": "Finish disc relocation first."})
                    return

                game.move_token(token_from, token_to)

                if game.check_win(player_num):
                    game.game_over = True
                    game.winner = player_num
                    game.awaiting_disc_relocation = False
                    room["move_log"].append(_fmt_move(player_num, token_from, token_to))
                    room["pending_turn"] = None

                    socketio.emit("state_update", {"state": _serialize(room)}, room=code)
                    return

                room["pending_turn"] = {
                    "player": player_num,
                    "token_from": token_from,
                    "token_to": token_to,
                }

                socketio.emit("state_update", {"state": _serialize(room)}, room=code)
                push_legal_disc_sources(room, sid)
                return

            if not game.awaiting_disc_relocation:
                emit("room_error", {"error": "Move a token first."})
                return

            pending = room.get("pending_turn")
            if pending is None:
                emit("room_error", {"error": "No pending token move found."})
                return

            if pending["player"] != player_num:
                emit("room_error", {"error": "Only the moving player may finish this relocation."})
                return

            disc_from = _require_pos(data, "disc_from")
            disc_to = _require_pos(data, "disc_to")

            game.relocate_disc(disc_from, disc_to)

            room["move_log"].append(_fmt_move(
                pending["player"],
                pending["token_from"],
                pending["token_to"],
                disc_from,
                disc_to,
            ))
            room["pending_turn"] = None

            socketio.emit("state_update", {"state": _serialize(room)}, room=code)

            if not game.game_over:
                next_sid = room["player_to_sid"].get(game.current_player)
                if next_sid:
                    push_legal_token_moves(room, next_sid)

        except Exception as exc:
            emit("room_error", {"error": str(exc)})

    @socketio.on("online_get_disc_destinations")
    def on_get_disc_destinations(data):
        sid = request.sid
        code = _sid_to_room.get(sid)
        if not code or code not in _rooms:
            emit("room_error", {"error": "Not in a room."})
            return

        room = _rooms[code]
        game = room["game"]
        player_num = room["sid_to_player"].get(sid)

        if player_num is None:
            emit("room_error", {"error": "You are not a player in this room."})
            return

        if game.game_over:
            emit("room_error", {"error": "Game is already over."})
            return

        if player_num != game.current_player:
            emit("room_error", {"error": "It is not your turn."})
            return

        if not game.awaiting_disc_relocation:
            emit("room_error", {"error": "Move a token first."})
            return

        pending = room.get("pending_turn")
        if pending is None or pending["player"] != player_num:
            emit("room_error", {"error": "No valid pending token move for this player."})
            return

        try:
            from_r = int(data["from_r"])
            from_c = int(data["from_c"])
            disc_from = (from_r, from_c)

            legal_sources = game.generate_valid_source_discs()
            if disc_from not in legal_sources:
                emit("room_error", {"error": "That disc is not a legal source."})
                return

            dests = game.generate_relocation_destinations(disc_from)
            emit("legal_disc_destinations", {"destinations": [list(d) for d in dests]})
        except Exception as exc:
            emit("room_error", {"error": str(exc)})

    @socketio.on("online_reset")
    def on_reset(data):
        sid = request.sid
        code = _sid_to_room.get(sid)
        if not code or code not in _rooms:
            emit("room_error", {"error": "Not in a room."})
            return

        room = _rooms[code]
        player_num = room["sid_to_player"].get(sid)
        if player_num != 1:
            emit("room_error", {"error": "Only the room host may start a new game."})
            return

        room["game"] = GameState()
        room["move_log"] = []
        room["pending_turn"] = None

        socketio.emit("state_update", {"state": _serialize(room)}, room=code)

        p1_sid = room["player_to_sid"].get(1)
        if p1_sid:
            push_legal_token_moves(room, p1_sid)

    @socketio.on("online_leave_room")
    def on_leave_room(data):
        sid = request.sid
        code = _sid_to_room.get(sid)
        if not code or code not in _rooms:
            emit("room_error", {"error": "Not in a room."})
            return

        room = _rooms[code]
        player_num = room["sid_to_player"].get(sid, "?")

        socketio.emit(
            "room_closed",
            {
                "left_player": player_num,
                "message": f"Player {player_num} left the room. The room has been closed.",
            },
            room=code,
        )

        _cleanup_room(socketio, code)
