from fastapi import APIRouter

from app.api.schemas import (
    GameStateResponse,
    MoveRequest,
    MoveResponse,
    PreviewRequest,
    PreviewResponse,
    SuggestionRequest,
    SuggestionResponse,
)
from app.application import PreviewMoveUseCase
from app.application.dto import GameState, SuggestionResult
from app.application.service import GameService
from app.domain.models import Board, MoveResult


def create_game_router(
    game_service: GameService,
    preview_move_use_case: PreviewMoveUseCase,
) -> APIRouter:
    router = APIRouter(tags=["game"])
    game_router = APIRouter(prefix="/api/game", tags=["game"])

    @game_router.post("/new", response_model=GameStateResponse)
    def create_new_game() -> GameStateResponse:
        game_state = game_service.create_game()
        return _to_game_state_response(game_state)

    @game_router.post("/move", response_model=MoveResponse)
    def apply_move(request: MoveRequest) -> MoveResponse:
        move_result = game_service.apply_move(
            board=request.board,
            direction=request.direction,
            score=request.score,
        )
        return _to_move_response(move_result)

    @router.post("/preview", response_model=PreviewResponse)
    def preview_move(request: PreviewRequest) -> PreviewResponse:
        preview_board = preview_move_use_case.execute(
            board=request.board,
            direction=request.direction,
        )
        return _to_preview_response(preview_board)

    @game_router.post("/suggest", response_model=SuggestionResponse)
    def get_suggestion(request: SuggestionRequest) -> SuggestionResponse:
        suggestion = game_service.get_suggestion(request.board)
        return _to_suggestion_response(suggestion)

    router.include_router(game_router)
    return router


def _to_game_state_response(game_state: GameState) -> GameStateResponse:
    return GameStateResponse(
        board=game_state.board,
        score=game_state.score,
        status=game_state.status,
    )


def _to_move_response(move_result: MoveResult) -> MoveResponse:
    return MoveResponse(
        board=move_result.board,
        score=move_result.score,
        changed=move_result.changed,
        status=move_result.status,
    )


def _to_preview_response(preview_board: Board) -> PreviewResponse:
    return PreviewResponse(
        board=preview_board,
    )


def _to_suggestion_response(suggestion: SuggestionResult) -> SuggestionResponse:
    return SuggestionResponse(
        move=suggestion.move,
        confidence=suggestion.confidence,
        explanation=suggestion.explanation,
    )
