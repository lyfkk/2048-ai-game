import pytest
from pydantic import ValidationError

from app.ai import HeuristicSuggestionProvider, LLMSuggestionProvider, create_suggestion_provider
from app.api import create_game_router
from app.api.schemas import MoveRequest, SuggestionRequest
from app.application import GameService, SuggestionResult
from app.config import Settings
from app.domain import GameEngine, GameStatus, MoveDirection
from app.domain.models import Board


class StubSuggestionProvider:
    def __init__(self, result: SuggestionResult) -> None:
        self._result = result

    def suggest(self, board: Board) -> SuggestionResult:
        return self._result


def create_test_router(suggestion_result: SuggestionResult | None = None):
    service = GameService(
        engine=GameEngine(),
        suggestion_provider=StubSuggestionProvider(
            suggestion_result
            or SuggestionResult(
                move=MoveDirection.LEFT,
                confidence=0.75,
                explanation="Stub suggestion.",
            )
        ),
    )
    return create_game_router(service)


def get_route_endpoint(router, path: str):
    for route in router.routes:
        if route.path == path:
            return route.endpoint

    raise AssertionError(f"Route {path} not found.")


def test_game_service_create_game_returns_initial_state() -> None:
    service = GameService(
        engine=GameEngine(),
        suggestion_provider=StubSuggestionProvider(
            SuggestionResult(
                move=MoveDirection.LEFT,
                confidence=0.5,
                explanation="Stub suggestion.",
            )
        ),
    )

    game_state = service.create_game()

    assert game_state.score == 0
    assert game_state.status == GameStatus.IN_PROGRESS
    assert len(game_state.board) == 4
    assert all(len(row) == 4 for row in game_state.board)


def test_game_service_get_suggestion_delegates_to_provider() -> None:
    expected = SuggestionResult(
        move=MoveDirection.RIGHT,
        confidence=0.75,
        explanation="Use the stubbed provider.",
    )
    service = GameService(
        engine=GameEngine(),
        suggestion_provider=StubSuggestionProvider(expected),
    )

    suggestion = service.get_suggestion([[None] * 4 for _ in range(4)])

    assert suggestion == expected


def test_create_suggestion_provider_falls_back_to_heuristic_without_api_key() -> None:
    settings = Settings(
        app_name="2048 AI Game",
        environment="test",
        debug=False,
        ai_provider="llm",
        openai_api_key=None,
        openai_base_url=None,
        openai_model=None,
    )

    provider = create_suggestion_provider(settings=settings, engine=GameEngine())

    assert isinstance(provider, HeuristicSuggestionProvider)


def test_create_suggestion_provider_returns_llm_provider_when_configured() -> None:
    settings = Settings(
        app_name="2048 AI Game",
        environment="test",
        debug=False,
        ai_provider="llm",
        openai_api_key="test-key",
        openai_base_url="https://example.invalid",
        openai_model="gpt-test",
    )

    provider = create_suggestion_provider(settings=settings, engine=GameEngine())

    assert isinstance(provider, LLMSuggestionProvider)


def test_new_game_endpoint_returns_initial_game_state() -> None:
    router = create_test_router()
    endpoint = get_route_endpoint(router, "/api/game/new")

    response = endpoint()

    assert response.score == 0
    assert response.status == GameStatus.IN_PROGRESS
    assert len(response.board) == 4
    assert all(len(row) == 4 for row in response.board)


def test_move_endpoint_returns_move_result() -> None:
    router = create_test_router()
    endpoint = get_route_endpoint(router, "/api/game/move")
    board: Board = [
        [2, None, None, None],
        [4, None, None, None],
        [8, None, None, None],
        [16, None, None, None],
    ]
    request = MoveRequest(
        board=board,
        direction=MoveDirection.LEFT,
        score=10,
    )

    response = endpoint(request)

    assert response.board == board
    assert response.score == 10
    assert response.changed is False
    assert response.status == GameStatus.IN_PROGRESS


def test_suggest_endpoint_returns_suggestion_result() -> None:
    router = create_test_router(
        SuggestionResult(
            move=MoveDirection.UP,
            confidence=0.9,
            explanation="Take the upward move.",
        )
    )
    endpoint = get_route_endpoint(router, "/api/game/suggest")
    request = SuggestionRequest(board=[[None] * 4 for _ in range(4)])

    response = endpoint(request)

    assert response.move == MoveDirection.UP
    assert response.confidence == 0.9
    assert response.explanation == "Take the upward move."


def test_move_endpoint_validates_board_shape() -> None:
    with pytest.raises(ValidationError):
        MoveRequest(
            board=[[2, 2], [None, None]],
            direction=MoveDirection.LEFT,
            score=0,
        )
