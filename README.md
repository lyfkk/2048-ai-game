# 2048 AI Game

## Overview

This project implements a simplified 2048-style game with AI move suggestion.

The focus is on clean architecture, correctness, and maintainability rather than UI complexity or performance optimizations.

## Tech Stack

- Python + FastAPI
- Server-rendered HTML + vanilla JavaScript
- pytest for testing

## Architecture

The codebase is structured to keep core logic independent from transport and UI layers:

- `domain`: game rules and engine
- `application`: use cases and orchestration
- `api`: HTTP layer
- `ai`: pluggable suggestion providers

This allows the game engine to remain fully testable without relying on HTTP or frontend concerns.

## Design Decisions

- A lightweight frontend is used to keep the focus on backend design and domain logic.
- Core game logic is isolated in a `GameEngine` to ensure correctness and testability.
- AI suggestion is implemented via a provider abstraction:
  - default: heuristic-based (deterministic and testable)
  - optional: LLM-based (enabled via environment variables)
- The system falls back to heuristic suggestions if the LLM provider is unavailable.

## Features (Planned / Implemented)

- 4x4 board initialization
- Move logic: left, right, up, down
- Tile spawning after valid moves
- Win / lose detection
- Score tracking
- AI move suggestion
- Frontend state persistence via `localStorage`

## Assumptions

The game starts with exactly two initial tiles, following the standard 2048 behavior,
to ensure a consistent and predictable starting state.

## Running Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## Running Tests

Backend:

```bash
.venv/bin/python -m pytest -q
```

Frontend:

```bash
npm run test:ui
```
