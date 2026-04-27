# Nonaga — Algorithmic Game Playing and Networked Implementation

This project is a digital implementation of the abstract two-player strategy game **Nonaga**. It includes a reusable Python rules engine, a browser-based interface for local play, an adversarial AI opponent, and a room-based online multiplayer mode using Flask-SocketIO.

The project was developed as part of the COMP3931 Individual Project dissertation:  
**Algorithmic Game Playing and Networked Implementation for the Nonaga Strategy Game**.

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