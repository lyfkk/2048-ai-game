"""Core domain models and game rules for the 2048 AI game."""

from app.domain.engine import GameEngine
from app.domain.models import Board, GameStatus, MoveDirection, MoveResult

__all__ = [
    "Board",
    "GameEngine",
    "GameStatus",
    "MoveDirection",
    "MoveResult",
]
