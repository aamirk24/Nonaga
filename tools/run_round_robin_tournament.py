import csv
import os
import sys
from collections import defaultdict
from itertools import combinations
from time import perf_counter

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ai.heuristics as heuristics_module
import ai.minimax as minimax_module
from ai.minimax import alphabeta_ordered_with_stats
from game.game_state import GameState


# --------------------------------------------------
# Tournament configuration
# --------------------------------------------------

GAMES_PER_MATCHUP = 20   # keep even so P1/P2 alternates fairly
MAX_TURNS = 100

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "tournament_results")
os.makedirs(OUTPUT_DIR, exist_ok=True)

GAMES_CSV = os.path.join(OUTPUT_DIR, "round_robin_games.csv")
SUMMARY_CSV = os.path.join(OUTPUT_DIR, "round_robin_summary.csv")


# --------------------------------------------------
# Agent shortlist (user-selected)
# --------------------------------------------------

AGENTS = [
    # Pruned depth 3, top 5 relocations
    {
        "name": "ABO_PR5_D3_H1",
        "search": "alphabeta_ordered",
        "depth": 3,
        "heuristic": "H1",
        "use_pruned_search": True,
        "pruned_max_relocs": 5,
        "note": "Pruned alpha-beta + move ordering, depth 3, top 5 relocations, H1",
    },
    {
        "name": "ABO_PR5_D3_H2",
        "search": "alphabeta_ordered",
        "depth": 3,
        "heuristic": "H2",
        "use_pruned_search": True,
        "pruned_max_relocs": 5,
        "note": "Pruned alpha-beta + move ordering, depth 3, top 5 relocations, H2",
    },
    {
        "name": "ABO_PR5_D3_H3",
        "search": "alphabeta_ordered",
        "depth": 3,
        "heuristic": "H3",
        "use_pruned_search": True,
        "pruned_max_relocs": 5,
        "note": "Pruned alpha-beta + move ordering, depth 3, top 5 relocations, H3",
    },

    # Pruned depth 4, top 5 relocations
    {
        "name": "ABO_PR5_D4_H3",
        "search": "alphabeta_ordered",
        "depth": 4,
        "heuristic": "H3",
        "use_pruned_search": True,
        "pruned_max_relocs": 5,
        "note": "Pruned alpha-beta + move ordering, depth 4, top 5 relocations, H3",
    },

    # Exact depth 1
    {
        "name": "ABO_D1_H1_EXACT",
        "search": "alphabeta_ordered",
        "depth": 1,
        "heuristic": "H1",
        "use_pruned_search": False,
        "pruned_max_relocs": 5,
        "note": "Exact alpha-beta + move ordering, depth 1, H1",
    },
    {
        "name": "ABO_D1_H2_EXACT",
        "search": "alphabeta_ordered",
        "depth": 1,
        "heuristic": "H2",
        "use_pruned_search": False,
        "pruned_max_relocs": 5,
        "note": "Exact alpha-beta + move ordering, depth 1, H2",
    },
    {
        "name": "ABO_D1_H3_EXACT",
        "search": "alphabeta_ordered",
        "depth": 1,
        "heuristic": "H3",
        "use_pruned_search": False,
        "pruned_max_relocs": 5,
        "note": "Exact alpha-beta + move ordering, depth 1, H3",
    },

    # Pruned depth 2, top 10 relocations
    {
        "name": "ABO_PR10_D2_H1",
        "search": "alphabeta_ordered",
        "depth": 2,
        "heuristic": "H1",
        "use_pruned_search": True,
        "pruned_max_relocs": 10,
        "note": "Pruned alpha-beta + move ordering, depth 2, top 10 relocations, H1",
    },
    {
        "name": "ABO_PR10_D2_H2",
        "search": "alphabeta_ordered",
        "depth": 2,
        "heuristic": "H2",
        "use_pruned_search": True,
        "pruned_max_relocs": 10,
        "note": "Pruned alpha-beta + move ordering, depth 2, top 10 relocations, H2",
    },
    {
        "name": "ABO_PR10_D2_H3",
        "search": "alphabeta_ordered",
        "depth": 2,
        "heuristic": "H3",
        "use_pruned_search": True,
        "pruned_max_relocs": 10,
        "note": "Pruned alpha-beta + move ordering, depth 2, top 10 relocations, H3",
    },
]


# --------------------------------------------------
# Helpers
# --------------------------------------------------

def configure_agent(agent):
    """
    Apply the heuristic and search configuration for one agent.
    This only affects the current tournament process.
    """
    heuristics_module.ACTIVE_HEURISTIC = agent["heuristic"]

    if hasattr(minimax_module, "configure_search"):
        minimax_module.configure_search(
            use_pruned_search=agent["use_pruned_search"],
            pruned_max_relocs=agent["pruned_max_relocs"],
        )
    else:
        minimax_module.USE_PRUNED_SEARCH = agent["use_pruned_search"]
        minimax_module.PRUNED_MAX_RELOCS = agent["pruned_max_relocs"]


def classify_matchup(agent_a, agent_b):
    """
    Label the purpose of the matchup for easier analysis in the CSV.
    """
    same_depth = agent_a["depth"] == agent_b["depth"]
    same_heuristic = agent_a["heuristic"] == agent_b["heuristic"]
    same_pruning = (
        agent_a["use_pruned_search"] == agent_b["use_pruned_search"]
        and agent_a["pruned_max_relocs"] == agent_b["pruned_max_relocs"]
    )

    if same_depth and not same_heuristic:
        return "heuristic_comparison"
    if same_heuristic and not same_depth:
        return "depth_comparison"
    if not same_pruning:
        return "pruning_comparison"
    return "mixed_comparison"


def search_move(state, agent):
    """
    Run one search and return (score, best_move, stats).
    """
    configure_agent(agent)

    if agent["search"] == "alphabeta_ordered":
        return alphabeta_ordered_with_stats(
            state,
            depth=agent["depth"],
            maximising=True
        )

    raise ValueError(f"Unknown search type: {agent['search']}")


def avg_or_zero(total, count):
    return total / count if count > 0 else 0.0


# --------------------------------------------------
# Game execution
# --------------------------------------------------

def play_one_game(agent_p1, agent_p2, max_turns=MAX_TURNS):
    """
    Play a single AI-vs-AI game and return a dict of per-game metrics.
    """
    state = GameState()

    per_player = {
        1: {
            "agent": agent_p1["name"],
            "move_count": 0,
            "total_move_time_ms": 0.0,
            "total_nodes": 0,
        },
        2: {
            "agent": agent_p2["name"],
            "move_count": 0,
            "total_move_time_ms": 0.0,
            "total_nodes": 0,
        },
    }

    turn_count = 0
    status = "completed"

    while not state.game_over and turn_count < max_turns:
        current_player = state.current_player
        current_agent = agent_p1 if current_player == 1 else agent_p2

        t0 = perf_counter()
        score, best_move, stats = search_move(state, current_agent)
        t1 = perf_counter()

        move_time_ms = (t1 - t0) * 1000

        per_player[current_player]["move_count"] += 1
        per_player[current_player]["total_move_time_ms"] += move_time_ms
        per_player[current_player]["total_nodes"] += stats.get("nodes_evaluated", 0)

        if best_move is None:
            state.game_over = True
            state.winner = 2 if current_player == 1 else 1
            status = "no_move_returned"
            break

        try:
            state.move_token(best_move["token_from"], best_move["token_to"])

            # Preserve your clarified project rule:
            # if token movement itself forms a winning shape, win immediately.
            if state.check_win(current_player):
                state.game_over = True
                state.winner = current_player
                state.awaiting_disc_relocation = False
            else:
                state.relocate_disc(best_move["disc_from"], best_move["disc_to"])

        except Exception as e:
            state.game_over = True
            state.winner = 2 if current_player == 1 else 1
            status = f"exception:{type(e).__name__}"
            break

        turn_count += 1

    if not state.game_over:
        status = "max_turns_exceeded"
        winner_player = 0
        winner_agent = "DRAW_OR_STALLED"
    else:
        winner_player = state.winner
        winner_agent = per_player[winner_player]["agent"] if winner_player in [1, 2] else "UNKNOWN"

    return {
        "winner_player": winner_player,
        "winner_agent": winner_agent,
        "turn_count": turn_count,
        "status": status,

        "p1_agent": agent_p1["name"],
        "p1_search": agent_p1["search"],
        "p1_depth": agent_p1["depth"],
        "p1_heuristic": agent_p1["heuristic"],
        "p1_use_pruned_search": agent_p1["use_pruned_search"],
        "p1_pruned_max_relocs": agent_p1["pruned_max_relocs"],
        "p1_note": agent_p1["note"],

        "p2_agent": agent_p2["name"],
        "p2_search": agent_p2["search"],
        "p2_depth": agent_p2["depth"],
        "p2_heuristic": agent_p2["heuristic"],
        "p2_use_pruned_search": agent_p2["use_pruned_search"],
        "p2_pruned_max_relocs": agent_p2["pruned_max_relocs"],
        "p2_note": agent_p2["note"],

        "p1_move_count": per_player[1]["move_count"],
        "p1_total_move_time_ms": round(per_player[1]["total_move_time_ms"], 3),
        "p1_avg_move_time_ms": round(avg_or_zero(per_player[1]["total_move_time_ms"], per_player[1]["move_count"]), 3),
        "p1_total_nodes": per_player[1]["total_nodes"],
        "p1_avg_nodes_per_move": round(avg_or_zero(per_player[1]["total_nodes"], per_player[1]["move_count"]), 3),

        "p2_move_count": per_player[2]["move_count"],
        "p2_total_move_time_ms": round(per_player[2]["total_move_time_ms"], 3),
        "p2_avg_move_time_ms": round(avg_or_zero(per_player[2]["total_move_time_ms"], per_player[2]["move_count"]), 3),
        "p2_total_nodes": per_player[2]["total_nodes"],
        "p2_avg_nodes_per_move": round(avg_or_zero(per_player[2]["total_nodes"], per_player[2]["move_count"]), 3),
    }


# --------------------------------------------------
# Tournament execution
# --------------------------------------------------

def run_tournament(agents, games_per_matchup=GAMES_PER_MATCHUP):
    if games_per_matchup % 2 != 0:
        raise ValueError("GAMES_PER_MATCHUP must be even so P1/P2 roles alternate fairly.")

    game_rows = []

    matchups = list(combinations(agents, 2))
    total_games = len(matchups) * games_per_matchup

    print(f"Agents: {len(agents)}")
    print(f"Matchups: {len(matchups)}")
    print(f"Games per matchup: {games_per_matchup}")
    print(f"Total games: {total_games}")
    print()

    global_game_index = 0

    for agent_a, agent_b in matchups:
        matchup_id = f"{agent_a['name']}__vs__{agent_b['name']}"
        matchup_type = classify_matchup(agent_a, agent_b)

        print("=" * 80)
        print(f"Matchup: {agent_a['name']} vs {agent_b['name']}")
        print(f"Type   : {matchup_type}")
        print(f"A note : {agent_a['note']}")
        print(f"B note : {agent_b['note']}")
        print("=" * 80)

        for i in range(games_per_matchup):
            # Alternate Player 1 and Player 2 to remove first-player bias.
            if i % 2 == 0:
                p1, p2 = agent_a, agent_b
            else:
                p1, p2 = agent_b, agent_a

            row = play_one_game(p1, p2)
            row["matchup_id"] = matchup_id
            row["matchup_type"] = matchup_type
            row["game_index_in_matchup"] = i + 1
            row["global_game_index"] = global_game_index + 1

            game_rows.append(row)
            global_game_index += 1

            print(
                f"Game {i + 1:02d}/{games_per_matchup} | "
                f"P1={p1['name']} vs P2={p2['name']} | "
                f"winner={row['winner_agent']} | turns={row['turn_count']} | status={row['status']}"
            )

        print()

    return game_rows


# --------------------------------------------------
# CSV writing
# --------------------------------------------------

def write_games_csv(rows, filepath):
    if not rows:
        return

    fieldnames = list(rows[0].keys())

    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_summary_rows(game_rows):
    grouped = defaultdict(list)
    for row in game_rows:
        grouped[row["matchup_id"]].append(row)

    summary_rows = []

    for matchup_id, rows in grouped.items():
        sample = rows[0]

        agent_a = matchup_id.split("__vs__")[0]
        agent_b = matchup_id.split("__vs__")[1]

        agent_a_wins = sum(1 for r in rows if r["winner_agent"] == agent_a)
        agent_b_wins = sum(1 for r in rows if r["winner_agent"] == agent_b)
        p1_wins = sum(1 for r in rows if r["winner_player"] == 1)
        p2_wins = sum(1 for r in rows if r["winner_player"] == 2)
        stalled = sum(1 for r in rows if r["winner_player"] not in [1, 2])

        avg_turns = sum(r["turn_count"] for r in rows) / len(rows)

        avg_p1_move_time = sum(r["p1_avg_move_time_ms"] for r in rows) / len(rows)
        avg_p2_move_time = sum(r["p2_avg_move_time_ms"] for r in rows) / len(rows)

        avg_p1_nodes = sum(r["p1_avg_nodes_per_move"] for r in rows) / len(rows)
        avg_p2_nodes = sum(r["p2_avg_nodes_per_move"] for r in rows) / len(rows)

        summary_rows.append({
            "matchup_id": matchup_id,
            "matchup_type": sample["matchup_type"],
            "agent_a": agent_a,
            "agent_b": agent_b,
            "games": len(rows),
            "agent_a_wins": agent_a_wins,
            "agent_b_wins": agent_b_wins,
            "p1_wins": p1_wins,
            "p2_wins": p2_wins,
            "stalled_or_drawn": stalled,
            "avg_turn_count": round(avg_turns, 3),
            "avg_p1_move_time_ms": round(avg_p1_move_time, 3),
            "avg_p2_move_time_ms": round(avg_p2_move_time, 3),
            "avg_p1_nodes_per_move": round(avg_p1_nodes, 3),
            "avg_p2_nodes_per_move": round(avg_p2_nodes, 3),
        })

    summary_rows.sort(key=lambda r: (r["matchup_type"], r["matchup_id"]))
    return summary_rows


def write_summary_csv(rows, filepath):
    if not rows:
        return

    fieldnames = list(rows[0].keys())

    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# --------------------------------------------------
# Main
# --------------------------------------------------

def main():
    print("Tournament shortlist:")
    for agent in AGENTS:
        print(f"  - {agent['name']}: {agent['note']}")
    print()

    game_rows = run_tournament(AGENTS, games_per_matchup=GAMES_PER_MATCHUP)
    write_games_csv(game_rows, GAMES_CSV)

    summary_rows = build_summary_rows(game_rows)
    write_summary_csv(summary_rows, SUMMARY_CSV)

    print(f"Saved per-game CSV to: {GAMES_CSV}")
    print(f"Saved summary CSV to: {SUMMARY_CSV}")

    # Restore default search mode after tournament
    if hasattr(minimax_module, "configure_search"):
        minimax_module.configure_search(use_pruned_search=False, pruned_max_relocs=5)


if __name__ == "__main__":
    main()