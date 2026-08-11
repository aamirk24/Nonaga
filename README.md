# Nonaga

**Algorithmic Game Playing and Networked Implementation for the Nonaga Strategy Game**

[![Tests](https://github.com/aamirk24/Nonaga/actions/workflows/tests.yml/badge.svg)](https://github.com/aamirk24/Nonaga/actions/workflows/tests.yml)

Nonaga is a browser-based implementation of the abstract two-player strategy
game. It combines a reusable Python rules engine, fixed-depth alpha-beta AI and
server-authoritative Socket.IO multiplayer.

I developed the project individually for the University of Leeds COMP3931
Individual Project dissertation.

> **Project status:** Complete academic prototype. The application runs locally
> and is not currently deployed.

## Screenshots

![Nonaga gameplay against the Medium AI](docs/images/nonaga-medium-ai.gif)

*Six moves against the fixed-depth Medium AI, including token movement, disc
relocation and server responses.*

| Main menu | Human versus AI |
|:---:|:---:|
| ![Nonaga main menu showing local, AI and online play modes](docs/images/nonaga-menu.jpg) | ![Nonaga game board in human-versus-AI mode](docs/images/nonaga-ai-game.jpg) |

## Engineering highlights

- One authoritative Python engine for local, AI and online play
- Fixed-depth minimax and alpha-beta search with move ordering
- Three handcrafted evaluation heuristics
- Search-only relocation pruning to control the game's large branching factor
- Server-authoritative, room-based multiplayer using Flask-SocketIO
- Cryptographically generated reconnect tokens and a 60-second reconnect window
- Tournament and benchmarking tools used to compare AI configurations
- 71 automated tests covering the engine, AI, REST integration, server
  configuration and Socket.IO multiplayer

## What is Nonaga?

Nonaga is played on a connected arrangement of hexagonal discs. Each player has
three tokens. A turn has two stages:

1. Move one token in a straight line until it reaches the furthest available
   disc in that direction.
2. Relocate an eligible unoccupied disc while keeping the board connected.

A player wins by arranging their three tokens into one of the game's winning
shapes: a straight line, triangle or tick.

The combination of token movement and disc relocation creates a large search
space: one token move can be followed by many possible source and destination
disc combinations.

## Application modes

- **Local multiplayer:** two players share one browser.
- **Human versus AI:** three difficulty profiles use different fixed depths,
  heuristics and relocation-pruning settings.
- **Online multiplayer:** two browsers join a room and play through a
  server-authoritative Socket.IO connection.

## Architecture

```mermaid
flowchart LR
    Browser["Canvas browser client"] -->|REST: local and AI play| Flask["Flask application"]
    Browser -->|Socket.IO: online play| Rooms["Room event handlers"]
    Flask --> Engine["Authoritative game engine"]
    Rooms --> Engine
    Flask --> Search["AI search and heuristics"]
    Search --> Engine
```

| Area | Responsibility |
|---|---|
| `game/` | Board representation, connectivity, legal moves, relocation and win detection |
| `ai/` | Evaluation heuristics, minimax, alpha-beta variants, move ordering and experimental search methods |
| `server/` | Flask routes, AI profiles, Socket.IO rooms, validation and reconnect handling |
| `client/` | HTML templates, CSS and Canvas-based JavaScript interfaces |
| `tests/` | Automated engine, AI and REST integration tests |
| `tools/` | Search benchmarks, AI tournaments and evaluation outputs |

Local play, AI play and online multiplayer all apply actions through the same
rules engine. In online mode, the server stores the canonical room state,
identifies the player associated with each connection and rejects actions that
do not match the current turn or game phase.

## AI design

The project contains several adversarial-search implementations for evaluation:

- baseline minimax
- alpha-beta pruning
- ordered alpha-beta pruning
- an ordered alpha-beta variant with a transposition table
- iterative deepening with a time budget

The final browser application uses **fixed-depth ordered alpha-beta**, not
iterative deepening. Its profiles are:

| Difficulty | Search depth | Heuristic | Search move generation |
|---|---:|---|---|
| Easy | 1 | H1 | Exact |
| Medium | 2 | H3 | Relocation-pruned, up to 10 candidates |
| Hard | 3 | H3 | Relocation-pruned, up to 5 candidates |

Relocation pruning applies only inside AI search. The rules engine and user
interfaces continue to use exact legal-move generation. Because the pruning
removes candidate moves, it improves practical response time but does not
preserve a guarantee of finding the globally optimal move.

### Handcrafted heuristics

- **H1 — token proximity:** rewards compact own-token positions relative to the
  opponent, with small adjacency and near-win tie-breakers.
- **H2 — adjacency:** extends H1 with a stronger reward for adjacent token pairs.
- **H3 — threat awareness:** extends H2 with a penalty when the opponent has an
  immediate winning token move.

Iterative deepening and transposition-table search remain available as
experimental comparison methods in `ai/minimax.py` and the benchmarking tools;
they were not used by the final evaluated browser agent.

## Evaluation

The repository includes the scripts and generated CSV outputs used to examine
search performance and playing strength.

| Evaluation evidence | Repository location |
|---|---|
| 2,250-game round-robin tournament | `tools/tournament_results/` |
| AI matchup summaries and move timings | `tools/tournament_results/round_robin_summary.csv` |
| Fixed-depth and iterative-search comparisons | `tools/search_comparison.csv` |
| Iterative deepening and transposition-table comparison | `tools/iterative_tt_comparison.csv` |
| LAN and internet multiplayer latency logs | `tools/latency_logs/` |

The measured timings are experimental results rather than universal performance
guarantees. They vary with the position, branching factor, pruning configuration
and hardware.

## Online multiplayer

Online play uses in-memory rooms managed by Flask-SocketIO:

1. Player 1 creates a four-digit room.
2. Player 2 joins using the room code.
3. The server assigns each connection a player number and reconnect token.
4. Clients submit intended actions; the server checks identity, turn order and
   legality before applying them to the canonical `GameState`.
5. If a player disconnects, they have 60 seconds to return with their reconnect
   token before forfeiting.
6. Player 1 acts as the room host and can start a new game for both players.

This is a local or controlled-deployment prototype. It does not provide
production authentication, persistent rooms, multi-worker state sharing, rate
limiting or a complete production deployment configuration.

## Technology stack

- Python 3.12
- NumPy
- Flask
- Flask-SocketIO, python-socketio and python-engineio
- HTML, CSS and JavaScript
- Canvas 2D API
- pytest

## Project structure

```text
Nonaga/
├── ai/                     # Search algorithms and evaluation heuristics
├── client/
│   ├── static/             # JavaScript and CSS
│   └── templates/          # Flask HTML templates
├── game/                   # Authoritative rules engine
├── server/                 # Flask routes and Socket.IO event handlers
├── tests/                  # Automated test suite
├── tools/                  # Benchmarks, tournaments and generated results
├── pytest.ini
├── requirements.txt        # Runtime dependencies
├── requirements-dev.txt    # Runtime and test dependencies
├── run.py                  # Browser application entry point
└── run_console.py          # Console interface
```

## Local setup

### 1. Clone and enter the repository

```bash
git clone https://github.com/aamirk24/Nonaga.git
cd Nonaga
```

### 2. Create and activate a virtual environment

macOS or Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

For the application:

```bash
python -m pip install -r requirements.txt
```

For development and tests:

```bash
python -m pip install -r requirements-dev.txt
```

### 4. Configure the server (optional)

The default configuration binds to `127.0.0.1:5000`, disables debug mode and
allows Socket.IO connections only from the two local browser origins. These
defaults work with the local run command below.

To override them, copy the environment template and edit only the values needed:

```bash
cp .env.example .env
```

| Variable | Purpose | Default |
|---|---|---|
| `NONAGA_HOST` | Server bind address | `127.0.0.1` |
| `NONAGA_PORT` | Server port | `5000` |
| `NONAGA_DEBUG` | Flask debug mode | `false` |
| `NONAGA_CORS_ALLOWED_ORIGINS` | Comma-separated Socket.IO browser origins | Local port 5000 origins |

Do not use `*` for `NONAGA_CORS_ALLOWED_ORIGINS` on an internet-facing host.

### 5. Run the application

```bash
python run.py
```

Open <http://127.0.0.1:5000>.

To try online multiplayer locally, open two browser windows, create a room in
one and join it from the other using the displayed code.

## Tests

Run the complete suite from the repository root:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The current suite contains 71 tests across ten files. The tests cover:

- board initialisation and connectivity
- token movement and disc relocation
- winning-shape detection
- complete move generation
- AI move legality and application
- ordered alpha-beta, transposition-table and iterative-deepening search paths
- consistency between a sequence of REST actions and direct engine actions
- server configuration parsing and safe defaults
- Socket.IO room creation, authorization, reconnection and room isolation

The current suite does not provide browser end-to-end testing or exhaustive
multiplayer concurrency and load testing.

## Known limitations

- The project has no live deployment.
- Game and room state exists only in application memory and is lost on restart.
- The local/AI REST mode uses one shared application-level game state.
- Multiplayer state is not designed for multiple server workers.
- Internet deployment still requires an explicit trusted-origin list and an
  appropriate production server configuration.
- Room codes are short and there is no rate limiting or production authentication.
- AI response time grows rapidly with search depth and position complexity.
- Search-only relocation pruning trades completeness for practical response time.
- Some client assets are loaded from public CDNs and therefore require internet
  access for the intended presentation.

## Academic context

This was an individual University of Leeds dissertation project. The repository
contains the implemented system and selected evaluation artefacts; it should be
assessed as an academic prototype rather than a production service.
