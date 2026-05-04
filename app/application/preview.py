from app.domain.engine import GameEngine
from app.domain.models import Board, MoveDirection


class PreviewMoveUseCase:
    def __init__(self, engine: GameEngine) -> None:
        self._engine = engine

    def execute(
        self,
        board: Board,
        direction: MoveDirection,
    ) -> Board:
        simulated_move = self._engine.simulate_move(
            board=board,
            direction=direction,
            current_score=0,
        )
        return simulated_move.board
