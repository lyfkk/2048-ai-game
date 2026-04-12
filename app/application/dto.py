from dataclasses import dataclass

from app.domain.models import Board, GameStatus, MoveDirection


@dataclass(frozen=True, slots=True)
class GameState:
    board: Board
    score: int
    status: GameStatus


@dataclass(frozen=True, slots=True)
class SuggestionResult:
    move: MoveDirection
    confidence: float | None
    explanation: str | None
