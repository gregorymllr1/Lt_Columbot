# bothunter

Probabilistic bot & swarm detection for Reddit threads.

See `docs/superpowers/specs/2026-04-19-reddit-bot-swarm-scanner-design.md` for the design.

## Setup

1. `python -m venv .venv && source .venv/Scripts/activate`  (Windows bash) or `source .venv/bin/activate` (Unix)
2. `pip install -e '.[dev]'`
3. Copy `.env.example` to `.env` and fill in credentials.
4. `bothunter serve` to start the local API on `localhost:8765`.

## Development

- Run tests: `pytest`
- Lint: `ruff check src tests`
