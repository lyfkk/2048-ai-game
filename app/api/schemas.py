from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.domain.models import GameStatus, MoveDirection


BoardPayload = list[list[int | None]]


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BoardRequest(APIModel):
    board: BoardPayload

    @field_validator("board")
    @classmethod
    def validate_board(cls, board: BoardPayload) -> BoardPayload:
        if len(board) != 4 or any(len(row) != 4 for row in board):
            raise ValueError("Board must be a 4x4 grid.")

        for row in board:
            for value in row:
                if value is not None and value <= 0:
                    raise ValueError("Board values must be positive integers or null.")

        return board


class GameStateResponse(APIModel):
    board: BoardPayload
    score: int
    status: GameStatus


class MoveRequest(BoardRequest):
    direction: MoveDirection
    score: int = Field(ge=0)


class MoveResponse(APIModel):
    board: BoardPayload
    score: int
    changed: bool
    status: GameStatus


class PreviewRequest(BoardRequest):
    direction: MoveDirection


class PreviewResponse(APIModel):
    board: BoardPayload


class SuggestionRequest(BoardRequest):
    pass


class SuggestionResponse(APIModel):
    move: MoveDirection
    confidence: float | None
    explanation: str | None
