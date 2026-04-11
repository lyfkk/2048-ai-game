# 2048 AI Game

## Project Overview

This project is a lightweight full-stack implementation of a 2048-style game with AI move suggestion. It uses a Python/FastAPI backend, a server-rendered HTML frontend, and vanilla JavaScript to keep the solution simple, testable, and easy to review.

## Features

- Core 2048 game logic with a 4x4 board
- Move handling for up, down, left, and right
- Score tracking and win/lose detection
- AI move suggestion with a heuristic provider and optional LLM-backed provider
- Frontend persistence with `localStorage`

## Architecture

- `domain`: game rules, board transformations, and the `GameEngine`
- `application`: orchestration services and application-level result models
- `api`: FastAPI request/response handling and validation
- `ai`: suggestion providers and board evaluation logic

## Assumptions

Although the requirement mentions a random number of initial `2` tiles, this implementation starts with exactly two initial `2` tiles to align with standard 2048 behavior and keep the opening state predictable.

## Running Locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

## Running With Docker

Recommended:

```bash
docker compose up --build
```

Then open `http://localhost:8000` in your browser.

Manual alternative:

```bash
docker build -t 2048-ai .
docker run -p 8000:8000 2048-ai
```

## Running Tests

Backend:

```bash
.venv/bin/python -m pytest -q
```

Frontend:

```bash
npm run test
```
