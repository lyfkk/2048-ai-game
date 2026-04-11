from typing import TYPE_CHECKING

from app.application.models import GameState, SuggestionResult
from app.domain.engine import GameEngine
from app.domain.models import Board, MoveDirection, MoveResult

if TYPE_CHECKING:
    from app.ai.providers import SuggestionProvider


class GameService:
    def __init__(
        self,
        engine: GameEngine,
        suggestion_provider: "SuggestionProvider",
    ) -> None:
        self._engine = engine
        self._suggestion_provider = suggestion_provider

    def create_game(self) -> GameState:
        board = self._engine.create_initial_board()
        status = self._engine.evaluate_status(board)
        return GameState(board=board, score=0, status=status)

    def apply_move(
        self,
        board: Board,
        direction: MoveDirection,
        score: int,
    ) -> MoveResult:
        return self._engine.move(board=board, direction=direction, current_score=score)

    def get_suggestion(self, board: Board) -> SuggestionResult:
        return self._suggestion_provider.suggest(board)
