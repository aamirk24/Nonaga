# Nonaga — Algorithmic Game Playing and Networked Implementation

This project is a digital implementation of the abstract two-player strategy game **Nonaga**. It includes a reusable Python rules engine, a browser-based interface for local play, an adversarial AI opponent, and a room-based online multiplayer mode using Flask-SocketIO.

The project was developed as part of the COMP3931 Individual Project dissertation:

**Algorithmic Game Playing and Networked Implementation for the Nonaga Strategy Game**

---

## Features

- Complete Nonaga rules engine implemented in Python
- Browser-based local play interface
- Human-vs-human local play
- Human-vs-AI play with configurable AI difficulty
- Ordered alpha-beta AI search with heuristic evaluation
- Search-time relocation pruning for practical AI response times
- Server-authoritative online multiplayer using Socket.IO
- Timed reconnect handling for online rooms
- Automated pytest test suite for engine, AI, and API behaviour
- Tournament and benchmarking scripts for AI evaluation

---

## Project Structure

```text
Nonaga/
├── ai/                 # AI search, heuristics, and move selection
├── client/             # Browser templates, JavaScript, and CSS
├── game/               # Core Nonaga rules engine and board logic
├── server/             # Flask routes and Socket.IO multiplayer server
├── tests/              # Automated pytest test suite
├── tournament/         # Tournament and evaluation-related scripts/data
├── run.py              # Main application entry point
├── requirements.txt    # Python dependencies
└── README.md           # Project documentation
```

Local development folders such as `.venv/`, `.idea/`, `.pytest_cache/`, and `__pycache__/` are intentionally excluded from the submitted project.

---

## Requirements

This project was developed and tested using **Python 3.12**.

The required Python packages are listed in:

```text
requirements.txt
```

The main dependencies include:

- Flask
- Flask-SocketIO
- NumPy
- pytest

---

## Setup Instructions

### 1. Open the Project Folder

Navigate into the root project directory:

```bash
cd Nonaga
```

The root directory should contain files such as:

```text
run.py
requirements.txt
README.md
```

---

### 2. Create a Virtual Environment

On macOS/Linux:

```bash
python -m venv .venv
```

On Windows:

```bash
python -m venv .venv
```

---

### 3. Activate the Virtual Environment

On macOS/Linux:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```bash
.venv\Scripts\Activate.ps1
```

On Windows Command Prompt:

```bash
.venv\Scripts\activate
```

After activation, the terminal should show `(.venv)` at the beginning of the command line.

---

### 4. Install Dependencies

Install all required packages using:

```bash
pip install -r requirements.txt
```

---

## Running the Application

Start the application from the root project directory:

```bash
python run.py
```

Then open the application in a web browser at:

```text
http://127.0.0.1:5000
```

The browser interface provides access to:

- Local human-vs-human play
- Human-vs-AI play
- Online multiplayer rooms

---

## Running Online Multiplayer Locally

To test online multiplayer on the same machine:

1. Start the server:

```bash
python run.py
```

2. Open two browser windows or tabs.

3. Go to:

```text
http://127.0.0.1:5000
```

4. Create a room in one window.

5. Join the room from the second window using the generated room code.

The multiplayer mode is server-authoritative. The server stores the canonical game state and validates all submitted actions before broadcasting updates to both players.

---

## Running Tests

Run the full automated test suite from the root project directory:

```bash
python -m pytest -q
```

The tests cover:

- Board initialisation
- Token movement
- Disc relocation
- Connectivity enforcement
- Win detection
- AI move legality
- REST/API consistency

A successful run should complete without failures.

---

## Core Design

The project uses an **engine-first architecture**. All game rules are implemented in a single authoritative Python engine inside the `game/` package.

The browser client and online multiplayer system do not decide legality independently. Instead, they request legal actions from the server and submit intended moves, which are validated by the shared engine.

This ensures that local play, AI play, and online multiplayer all use the same rule semantics.

---

## AI System

The AI subsystem is implemented in the `ai/` package. It includes:

- Minimax baseline search
- Alpha-beta pruning
- Ordered alpha-beta search
- Heuristic evaluation functions
- Search-only relocation pruning
- Move ordering
- Transposition-table support

The strongest practical evaluated configuration in the dissertation was the ordered alpha-beta agent using relocation pruning and the H3 threat-aware heuristic.

---

## Online Multiplayer

Online multiplayer is implemented using Flask-SocketIO.

The server holds the canonical game state for each room. Clients submit intended actions, and the server validates them before broadcasting updated state to both players.

The online system supports:

- Room creation
- Room joining
- Server-authoritative move validation
- Partial-turn handling
- Timed reconnect handling
- Room cleanup after disconnect timeout

This is an academic prototype intended for local or controlled deployment. It does not include production authentication, persistent room storage, rate limiting, or hardened CORS configuration.

---

## Evaluation Artefacts

The project includes tournament and benchmarking support used to evaluate AI strength and performance. Tournament scripts and generated CSV outputs may be located in the `tournament/` directory, depending on the submitted version of the project.

The dissertation evaluation was based on:

- A 2,250-game round-robin AI tournament
- AI move-time and node-count logging
- Browser-side latency logs for LAN and internet multiplayer sessions

Generated logs and CSV files are project outputs rather than external datasets.

---

## Security and Deployment Notes

This project is intended as an academic prototype, not a production-ready public game server.

Known production limitations include:

- No user authentication
- No persistent database-backed room storage
- No rate limiting
- In-memory game rooms only
- Development-oriented server configuration
- Open CORS configuration for controlled testing

These limitations are discussed in the dissertation as future work.

---

## External Material

No ready-made Nonaga game engine, AI implementation, multiplayer server, or browser client was incorporated into the submitted solution.

The project uses third-party open-source Python and JavaScript libraries only as supporting infrastructure. All core rule logic, move generation, win detection, AI search procedures, tests, server routes, Socket.IO room handling, and browser interaction logic were developed for this project.

---

## Author

Aamir Khan  
BSc Computer Science  
University of Leeds  
COMP3931 Individual Project  
2025/26