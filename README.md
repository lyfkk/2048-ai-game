# 2048+

## Project Overview

This project is a lightweight full-stack implementation of a 2048-style game with AI move suggestion. I used a Python/FastAPI backend with a server-rendered HTML frontend and vanilla JavaScript to keep it simple, testable, and easy to review.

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

## AI Integration

- Suggestions use a provider-based design
- By default, the app uses a deterministic heuristic provider
- The backend computes valid moves first, and the optional LLM selects from those candidates
- If the LLM is unavailable or returns something unusable, the app falls back to the heuristic provider
- To enable LLM suggestions, set `AI_PROVIDER=llm` and provide an `OPENAI_API_KEY` in `.env`

## Assumptions

- The game starts with exactly two initial `2` tiles to make the game more predictable. 
- New tiles are generated as `2` or `4`, with `2` favored by default.
- The game state is stored in `localStorage` so it can persist across refreshes.
- The AI provider is configurable, and defaults to a heuristic strategy if no API key is provided.

## Running Locally

If `python` is not available in your environment, use `python3` instead.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
npm install
cp .env.example .env
python3 -m uvicorn app.main:app --reload
```

## Running With Docker

Recommended:

```bash
docker compose up --build
```

The app runs out of the box with no extra setup. It uses the heuristic AI provider by default, so no API key is needed.

If you want to try LLM-based suggestions, copy the example environment file first:

```bash
cp .env.example .env
```

Then set:

```bash
AI_PROVIDER=llm
OPENAI_API_KEY=your_api_key_here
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
npm install
npm run test
```
