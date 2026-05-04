import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.ai import HeuristicSuggestionProvider, LLMSuggestionProvider, create_suggestion_provider
from app.ai.providers import _build_move_candidates
from app.api import create_game_router
from app.api.schemas import MoveRequest, PreviewRequest, SuggestionRequest
from app.application import GameService, PreviewMoveUseCase, SuggestionResult
from app.config import Settings
from app.domain import GameEngine, GameStatus, MoveDirection
from app.domain.models import Board


class StubSuggestionProvider:
    def __init__(self, result: SuggestionResult) -> None:
        self._result = result

    def suggest(self, board: Board) -> SuggestionResult:
        return self._result


def create_test_router(suggestion_result: SuggestionResult | None = None):
    engine = GameEngine()
    service = GameService(
        engine=engine,
        suggestion_provider=StubSuggestionProvider(
            suggestion_result
            or SuggestionResult(
                move=MoveDirection.LEFT,
                confidence=0.75,
                explanation="Stub suggestion.",
            )
        ),
    )
    preview_use_case = PreviewMoveUseCase(engine=engine)
    return create_game_router(service, preview_use_case)


def get_route_endpoint(router, path: str):
    for route in router.routes:
        if route.path == path:
            return route.endpoint

    raise AssertionError(f"Route {path} not found.")


def create_test_client(
    suggestion_result: SuggestionResult | None = None,
) -> TestClient:
    app = FastAPI()
    app.include_router(create_test_router(suggestion_result))
    return TestClient(app)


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


def test_preview_move_use_case_uses_simulated_board_only() -> None:
    preview_use_case = PreviewMoveUseCase(engine=GameEngine())
    board: Board = [
        [2, None, 2, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    preview = preview_use_case.execute(board, MoveDirection.LEFT)

    assert preview == [
        [4, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    assert board == [
        [2, None, 2, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]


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


def test_llm_provider_falls_back_when_api_key_is_missing() -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key=None,
    )
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    assert provider.suggest(board) == heuristic_provider.suggest(board)


def test_llm_provider_falls_back_on_timeout(monkeypatch) -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key="test-key",
    )
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    def raise_timeout(current_board: Board, candidates) -> str:
        raise TimeoutError("timed out")

    monkeypatch.setattr(provider, "_request_llm_response", raise_timeout)

    assert provider.suggest(board) == heuristic_provider.suggest(board)


def test_llm_provider_falls_back_on_invalid_move(monkeypatch) -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key="test-key",
    )
    board: Board = [
        [2, None, None, None],
        [4, None, None, None],
        [8, None, None, None],
        [16, None, None, None],
    ]

    monkeypatch.setattr(
        provider,
        "_request_llm_response",
        lambda current_board, candidates: '{"move":"left","explanation":"Move left."}',
    )

    assert provider.suggest(board) == heuristic_provider.suggest(board)


def test_llm_provider_returns_valid_remote_suggestion(monkeypatch) -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key="test-key",
    )
    board: Board = [
        [2, None, 2, None],
        [4, None, 4, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    monkeypatch.setattr(
        provider,
        "_request_llm_response",
        lambda current_board, candidates: (
            '{"move":"right","explanation":"Keeps stronger merge options open."}'
        ),
    )

    result = provider.suggest(board)

    assert result.move == MoveDirection.RIGHT
    assert result.confidence is None
    assert result.explanation == "Keeps stronger merge options open."


def test_llm_provider_trims_explanation_to_one_sentence(monkeypatch) -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key="test-key",
    )
    board: Board = [
        [2, None, 2, None],
        [4, None, 4, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    monkeypatch.setattr(
        provider,
        "_request_llm_response",
        lambda current_board, candidates: (
            '{"move":"right","explanation":"Keeps stronger merge options open. '
            'It also keeps the edge stable."}'
        ),
    )

    result = provider.suggest(board)

    assert result.explanation == "Keeps stronger merge options open."


def test_llm_provider_uses_heuristic_style_explanation_when_missing(monkeypatch) -> None:
    engine = GameEngine()
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider = LLMSuggestionProvider(
        heuristic_provider=heuristic_provider,
        engine=engine,
        api_key="test-key",
    )
    board: Board = [
        [2, None, 2, None],
        [4, None, 4, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    monkeypatch.setattr(
        provider,
        "_request_llm_response",
        lambda current_board, candidates: '{"move":"right"}',
    )

    result = provider.suggest(board)

    assert result.explanation in {
        "Creates merges and keeps the board open.",
        "Creates a merge opportunity.",
        "Keeps more empty space available.",
        "Maintains board flexibility.",
    }


def test_candidate_generation_returns_only_valid_moves_with_board_stats() -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]

    candidates = _build_move_candidates(engine, board)

    assert [candidate.move for candidate in candidates] == [
        MoveDirection.UP,
        MoveDirection.DOWN,
        MoveDirection.LEFT,
        MoveDirection.RIGHT,
    ]

    left_candidate = next(
        candidate for candidate in candidates if candidate.move == MoveDirection.LEFT
    )
    assert left_candidate.score_gain == 12
    assert left_candidate.empty_cells == 14
    assert left_candidate.board == [
        [4, None, None, None],
        [8, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]


def test_llm_provider_extracts_text_from_responses_api_output_text() -> None:
    engine = GameEngine()
    provider = LLMSuggestionProvider(
        heuristic_provider=HeuristicSuggestionProvider(engine=engine),
        engine=engine,
        api_key="test-key",
    )

    response_body = {
        "id": "resp_123",
        "output_text": '{"move":"up","explanation":"Preserves open space."}',
    }

    assert provider._extract_response_text(response_body) == (
        '{"move":"up","explanation":"Preserves open space."}'
    )


def test_llm_provider_extracts_text_from_responses_api_output_items() -> None:
    engine = GameEngine()
    provider = LLMSuggestionProvider(
        heuristic_provider=HeuristicSuggestionProvider(engine=engine),
        engine=engine,
        api_key="test-key",
    )

    response_body = {
        "id": "resp_123",
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": '{"move":"down","explanation":"Creates room."}',
                    }
                ],
            }
        ],
    }

    assert provider._extract_response_text(response_body) == (
        '{"move":"down","explanation":"Creates room."}'
    )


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


def test_preview_endpoint_returns_simulated_move_result() -> None:
    router = create_test_router()
    endpoint = get_route_endpoint(router, "/preview")
    request = PreviewRequest(
        board=[
            [2, None, 2, None],
            [None, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
        ],
        direction=MoveDirection.LEFT,
    )

    response = endpoint(request)

    assert response.board == [
        [4, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]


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


def test_preview_endpoint_validates_board_shape() -> None:
    with pytest.raises(ValidationError):
        PreviewRequest(
            board=[[2, 2], [None, None]],
            direction=MoveDirection.LEFT,
        )


def test_move_endpoint_accepts_valid_http_request() -> None:
    client = create_test_client()

    response = client.post(
        "/api/game/move",
        json={
            "board": [
                [2, None, None, None],
                [4, None, None, None],
                [8, None, None, None],
                [16, None, None, None],
            ],
            "direction": "left",
            "score": 10,
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "board": [
            [2, None, None, None],
            [4, None, None, None],
            [8, None, None, None],
            [16, None, None, None],
        ],
        "score": 10,
        "changed": False,
        "status": "in_progress",
    }


def test_preview_endpoint_accepts_valid_http_request() -> None:
    client = create_test_client()

    response = client.post(
        "/preview",
        json={
            "board": [
                [2, None, 2, None],
                [None, None, None, None],
                [None, None, None, None],
                [None, None, None, None],
            ],
            "direction": "left",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "board": [
            [4, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
        ],
    }


def test_move_endpoint_returns_422_for_invalid_http_body() -> None:
    client = create_test_client()

    response = client.post(
        "/api/game/move",
        json={
            "board": [[2, 2], [None, None]],
            "direction": "left",
            "score": 0,
        },
    )

    assert response.status_code == 422


def test_preview_endpoint_returns_422_for_invalid_http_body() -> None:
    client = create_test_client()

    response = client.post(
        "/preview",
        json={
            "board": [[2, 2], [None, None]],
            "direction": "left",
        },
    )

    assert response.status_code == 422


def test_suggest_endpoint_accepts_valid_http_request() -> None:
    client = create_test_client(
        SuggestionResult(
            move=MoveDirection.UP,
            confidence=0.9,
            explanation="Take the upward move.",
        )
    )

    response = client.post(
        "/api/game/suggest",
        json={"board": [[None] * 4 for _ in range(4)]},
    )

    assert response.status_code == 200
    assert response.json() == {
        "move": "up",
        "confidence": 0.9,
        "explanation": "Take the upward move.",
    }
