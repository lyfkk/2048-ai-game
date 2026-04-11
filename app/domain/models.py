from dataclasses import dataclass
from enum import StrEnum
from typing import TypeAlias


CellValue: TypeAlias = int | None
Board: TypeAlias = list[list[CellValue]]
Line: TypeAlias = list[CellValue]


class MoveDirection(StrEnum):
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class GameStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    WON = "won"
    LOST = "lost"


@dataclass(frozen=True, slots=True)
class MoveResult:
    board: Board
    score: int
    changed: bool
    status: GameStatus
