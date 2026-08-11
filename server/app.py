from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO

import ai.heuristics as heuristics_module
import ai.minimax as minimax_module
from ai.minimax import alphabeta_ordered_with_stats
from game.game_state import GameState
from game.notation import move_to_notation
from server.config import settings
from server.socketio_events import register_events

app = Flask(
    __name__,
    template_folder="../client/templates",
    static_folder="../client/static"
)

socketio = SocketIO(
    app,
    cors_allowed_origins=list(settings.cors_allowed_origins),
    async_mode="threading",
)
register_events(socketio)

# ── Single-player game instance (local / AI modes) ────────────────────────────
game = GameState()
move_log = []
pending_turn = None

AI_PROFILES = {
    "easy":   {"heuristic": "H1", "depth": 1, "use_pruned_search": False, "pruned_max_relocs": 5,  "label": "ABO_D1_H1_EXACT"},
    "medium": {"heuristic": "H3", "depth": 2, "use_pruned_search": True,  "pruned_max_relocs": 10, "label": "ABO_PR10_D2_H3"},
    "hard":   {"heuristic": "H3", "depth": 3, "use_pruned_search": True,  "pruned_max_relocs": 5,  "label": "ABO_PR5_D3_H3"},
}


def json_error(message, status=400):
    return jsonify({"error": message}), status


def require_position(data, key):
    if key not in data:
        raise ValueError(f"Missing '{key}'.")
    value = data[key]
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"'{key}' must be a 2-item position [row, col].")
    try:
        return (int(value[0]), int(value[1]))
    except (TypeError, ValueError):
        raise ValueError(f"'{key}' must contain integers.")


def format_move_entry(player, token_from, token_to, disc_from=None, disc_to=None):
    token_part = f"{move_to_notation(token_from)}→{move_to_notation(token_to)}"
    if disc_from is None or disc_to is None:
        return f"P{player}: {token_part}"
    disc_part = f"{move_to_notation(disc_from)}→{move_to_notation(disc_to)}"
    return f"P{player}: {token_part}, disc {disc_part}"


def serialize_state():
    data = game.to_dict()
    data["move_log"] = move_log
    return data


def set_immediate_win_if_needed(player):
    if game.check_win(player):
        game.game_over = True
        game.winner = player
        game.awaiting_disc_relocation = False
        return True
    return False


def run_ai_search_with_profile(state, profile):
    prev_heuristic  = getattr(heuristics_module, "ACTIVE_HEURISTIC", "H1")
    prev_pruned     = getattr(minimax_module, "USE_PRUNED_SEARCH", False)
    prev_max_relocs = getattr(minimax_module, "PRUNED_MAX_RELOCS", 5)
    try:
        heuristics_module.ACTIVE_HEURISTIC = profile["heuristic"]
        if hasattr(minimax_module, "configure_search"):
            minimax_module.configure_search(
                use_pruned_search=profile["use_pruned_search"],
                pruned_max_relocs=profile["pruned_max_relocs"],
            )
        else:
            minimax_module.USE_PRUNED_SEARCH = profile["use_pruned_search"]
            minimax_module.PRUNED_MAX_RELOCS = profile["pruned_max_relocs"]
        score, best_move, stats = alphabeta_ordered_with_stats(
            state, depth=profile["depth"], maximising=True
        )
        return score, best_move, stats
    finally:
        heuristics_module.ACTIVE_HEURISTIC = prev_heuristic
        if hasattr(minimax_module, "configure_search"):
            minimax_module.configure_search(
                use_pruned_search=prev_pruned, pruned_max_relocs=prev_max_relocs
            )
        else:
            minimax_module.USE_PRUNED_SEARCH = prev_pruned
            minimax_module.PRUNED_MAX_RELOCS = prev_max_relocs


# ── Page routes ───────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("menu.html")


@app.route("/game")
def game_page():
    try:
        return render_template("game.html")
    except Exception as e:
        return json_error(f"Failed to render game page: {e}", 500)


@app.route("/online")
def online_page():
    try:
        return render_template("online.html")
    except Exception as e:
        return json_error(f"Failed to render online page: {e}", 500)


# ── REST API (unchanged — used by local / AI modes) ───────────────────────────

@app.route("/state")
def get_state():
    return jsonify(serialize_state())


@app.route("/legal_token_moves")
def legal_token_moves():
    try:
        player = game.current_player
        moves = game.generate_token_moves(player)
        payload = [{"from": list(a), "to": list(b)} for (a, b) in moves]
        return jsonify({"moves": payload})
    except Exception as e:
        return json_error(f"Failed to generate legal token moves: {e}")


@app.route("/legal_disc_sources")
def legal_disc_sources():
    try:
        if not game.awaiting_disc_relocation:
            raise ValueError("Move a token first.")
        sources = game.generate_valid_source_discs()
        payload = [list(src) for src in sources]
        return jsonify({"sources": payload})
    except Exception as e:
        return json_error(f"Failed to generate legal disc sources: {e}")


@app.route("/legal_disc_destinations")
def legal_disc_destinations():
    try:
        if not game.awaiting_disc_relocation:
            raise ValueError("Move a token first.")
        if "from_r" not in request.args or "from_c" not in request.args:
            raise ValueError("Query params 'from_r' and 'from_c' are required.")
        from_r = int(request.args["from_r"])
        from_c = int(request.args["from_c"])
        destinations = game.generate_relocation_destinations((from_r, from_c))
        payload = [list(dest) for dest in destinations]
        return jsonify({"destinations": payload})
    except Exception as e:
        return json_error(f"Failed to generate legal disc destinations: {e}")


@app.route("/move", methods=["POST"])
def move():
    global pending_turn, move_log
    try:
        data = request.get_json(silent=True)
        if data is None:
            return jsonify({"error": "Request body must be valid JSON."}), 400
        token_from = tuple(data["token_from"])
        token_to   = tuple(data["token_to"])
        has_disc_from = "disc_from" in data
        has_disc_to   = "disc_to"   in data
        if has_disc_from != has_disc_to:
            return jsonify({"error": "Provide both disc_from and disc_to, or neither."}), 400

        if not has_disc_from and not has_disc_to:
            if game.awaiting_disc_relocation:
                return jsonify({"error": "Finish the disc relocation first."}), 400
            player = game.current_player
            game.move_token(token_from, token_to)
            if set_immediate_win_if_needed(player):
                move_log.append(format_move_entry(player, token_from, token_to))
                pending_turn = None
                return jsonify(serialize_state())
            pending_turn = {"player": player, "token_from": token_from, "token_to": token_to}
            return jsonify(serialize_state())

        disc_from = tuple(data["disc_from"])
        disc_to   = tuple(data["disc_to"])
        if not game.awaiting_disc_relocation:
            player = game.current_player
            game.move_token(token_from, token_to)
            if set_immediate_win_if_needed(player):
                move_log.append(format_move_entry(player, token_from, token_to))
                pending_turn = None
                return jsonify(serialize_state())
            pending_turn = {"player": player, "token_from": token_from, "token_to": token_to}
        else:
            if pending_turn is not None:
                if token_from != pending_turn["token_from"] or token_to != pending_turn["token_to"]:
                    return jsonify({"error": "Relocation must match the pending token move."}), 400
                player     = pending_turn["player"]
                token_from = pending_turn["token_from"]
                token_to   = pending_turn["token_to"]
            else:
                player = game.current_player
        game.relocate_disc(disc_from, disc_to)
        move_log.append(format_move_entry(player, token_from, token_to, disc_from, disc_to))
        pending_turn = None
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(serialize_state())


@app.route("/ai_move", methods=["POST"])
def ai_move():
    global pending_turn, move_log
    try:
        if game.game_over:
            return json_error("Game is already over.")
        if game.awaiting_disc_relocation:
            return json_error("Cannot ask AI to move mid-turn.")
        if game.current_player != 2:
            return json_error("It is not the AI's turn.")
        mode = request.args.get("mode", "medium").lower()
        if mode not in AI_PROFILES:
            return json_error(f"Unknown AI mode: {mode}")
        profile = AI_PROFILES[mode]
        player  = game.current_player
        score, best_move, stats = run_ai_search_with_profile(game, profile)
        if best_move is None:
            return json_error("AI could not find a legal move.")
        token_from = best_move["token_from"]
        token_to   = best_move["token_to"]
        disc_from  = best_move["disc_from"]
        disc_to    = best_move["disc_to"]
        game.move_token(token_from, token_to)
        if set_immediate_win_if_needed(player):
            move_log.append(format_move_entry(player, token_from, token_to))
        else:
            game.relocate_disc(disc_from, disc_to)
            move_log.append(format_move_entry(player, token_from, token_to, disc_from, disc_to))
        pending_turn = None
        data = serialize_state()
        data["ai_mode"]            = mode
        data["ai_profile"]         = profile["label"]
        data["ai_score"]           = score
        data["ai_nodes_evaluated"] = stats.get("nodes_evaluated", 0)
        data["ai_move"]            = {
            "token_from": list(token_from), "token_to": list(token_to),
            "disc_from":  list(disc_from),  "disc_to":  list(disc_to),
        }
        return jsonify(data)
    except Exception as e:
        pending_turn = None
        return json_error(f"AI move failed: {e}")


@app.route("/reset", methods=["POST"])
def reset():
    global game, move_log, pending_turn
    game = GameState()
    move_log = []
    pending_turn = None
    return jsonify(serialize_state())


if __name__ == "__main__":
    socketio.run(
        app,
        host=settings.host,
        port=settings.port,
        debug=settings.debug,
    )
