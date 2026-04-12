from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.application.dto import SuggestionResult
from app.config import Settings
from app.domain.engine import GameEngine
from app.domain.models import Board, MoveDirection


class SuggestionProvider(Protocol):
    def suggest(self, board: Board) -> SuggestionResult:
        """Return the recommended move for the given board."""


@dataclass(frozen=True, slots=True)
class _MoveCandidate:
    move: MoveDirection
    score_gain: int
    empty_cells: int
    board: Board


class BoardEvaluator:
    # Prefer emptiness strongly to avoid early dead-ends
    EMPTY_CELL_WEIGHT = 100.0
    MAX_TILE_WEIGHT = 1.0
    MONOTONICITY_WEIGHT = 4.0

    def evaluate(self, board: Board) -> float:
        empty_cell_score = self._count_empty_cells(board) * self.EMPTY_CELL_WEIGHT
        max_tile_score = self._max_tile(board) * self.MAX_TILE_WEIGHT
        monotonicity_score = self._monotonicity_score(board) * self.MONOTONICITY_WEIGHT
        return empty_cell_score + max_tile_score + monotonicity_score

    def _count_empty_cells(self, board: Board) -> int:
        return sum(1 for row in board for value in row if value is None)

    def _max_tile(self, board: Board) -> int:
        return max((value or 0) for row in board for value in row)

    def _monotonicity_score(self, board: Board) -> int:
        row_score = sum(self._line_monotonicity(row) for row in board)
        column_score = sum(
            self._line_monotonicity(column)
            for column in zip(*board)
        )
        return row_score + column_score

    def _line_monotonicity(self, line: tuple[int | None, ...] | list[int | None]) -> int:
        values = [value for value in line if value is not None]
        if len(values) < 2:
            return 0

        non_decreasing = sum(
            1
            for left, right in zip(values, values[1:])
            if left <= right
        )
        non_increasing = sum(
            1
            for left, right in zip(values, values[1:])
            if left >= right
        )
        return max(non_decreasing, non_increasing)


@dataclass(frozen=True, slots=True)
class _ScoredSuggestion:
    candidate: _MoveCandidate
    score: float


def _count_empty_cells(board: Board) -> int:
    return sum(1 for row in board for value in row if value is None)


def _build_move_candidates(engine: GameEngine, board: Board) -> list[_MoveCandidate]:
    candidates: list[_MoveCandidate] = []

    for direction in MoveDirection:
        simulated_result = engine.simulate_move(
            board=board,
            direction=direction,
            current_score=0,
        )
        if not simulated_result.changed:
            continue

        candidates.append(
            _MoveCandidate(
                move=direction,
                score_gain=simulated_result.score,
                empty_cells=_count_empty_cells(simulated_result.board),
                board=simulated_result.board,
            )
        )

    return candidates


class HeuristicSuggestionProvider:
    def __init__(
        self,
        engine: GameEngine,
        evaluator: BoardEvaluator | None = None,
    ) -> None:
        self._engine = engine
        self._evaluator = evaluator or BoardEvaluator()

    def suggest(self, board: Board) -> SuggestionResult:
        candidates = self._build_candidates(board)
        scored_candidates = self._score_moves(candidates)

        if not scored_candidates:
            return SuggestionResult(
                move=MoveDirection.LEFT,
                confidence=0.0,
                explanation="No moves remain.",
            )

        best_candidate = max(scored_candidates, key=lambda candidate: candidate.score)
        confidence = self._confidence(scored_candidates, best_candidate)
        explanation = self._build_explanation(board, best_candidate.candidate)

        return SuggestionResult(
            move=best_candidate.candidate.move,
            confidence=confidence,
            explanation=explanation,
        )

    def _build_candidates(self, board: Board) -> list[_MoveCandidate]:
        return _build_move_candidates(self._engine, board)

    def _score_moves(self, candidates: list[_MoveCandidate]) -> list[_ScoredSuggestion]:
        return [
            _ScoredSuggestion(
                candidate=candidate,
                score=self._evaluator.evaluate(candidate.board) + (candidate.score_gain * 10.0),
            )
            for candidate in candidates
        ]

    def _confidence(
        self,
        candidates: list[_ScoredSuggestion],
        best_candidate: _ScoredSuggestion,
    ) -> float:
        if len(candidates) == 1:
            return 1.0

        ordered_candidates = sorted(
            candidates,
            key=lambda candidate: candidate.score,
            reverse=True,
        )
        second_best_score = ordered_candidates[1].score
        if best_candidate.score > second_best_score:
            return 0.75
        return 0.5

    def explanation_for_move(self, board: Board, move: MoveDirection) -> str:
        candidate = next(
            (candidate for candidate in self._build_candidates(board) if candidate.move == move),
            None,
        )
        if candidate is None:
            return "Maintains board flexibility."
        return self._build_explanation(board, candidate)

    def _build_explanation(
        self,
        board: Board,
        candidate: _MoveCandidate,
    ) -> str:
        current_empty_cells = _count_empty_cells(board)

        if candidate.score_gain > 0 and candidate.empty_cells > current_empty_cells:
            return "Creates merges and keeps the board open."

        if candidate.score_gain > 0:
            return "Creates a merge opportunity."

        if candidate.empty_cells > current_empty_cells:
            return "Keeps more empty space available."

        return "Maintains board flexibility."


class LLMSuggestionProvider:
    DEFAULT_BASE_URL = "https://api.openai.com/v1"
    DEFAULT_MODEL = "gpt-4o-mini"
    REQUEST_TIMEOUT_SECONDS = 4.0

    def __init__(
        self,
        heuristic_provider: HeuristicSuggestionProvider,
        engine: GameEngine,
        api_key: str | None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self._heuristic_provider = heuristic_provider
        self._engine = engine
        self._api_key = api_key
        self._base_url = base_url
        self._model = model

    @property
    def is_available(self) -> bool:
        return bool(self._api_key)

    def suggest(self, board: Board) -> SuggestionResult:
        heuristic_result = self._heuristic_provider.suggest(board)
        candidates = _build_move_candidates(self._engine, board)

        if not self.is_available or not candidates:
            return heuristic_result

        try:
            response_text = self._request_llm_response(board, candidates)
            suggestion = self._parse_response_text(response_text, board, candidates)
            if suggestion is not None:
                return suggestion
        except (TimeoutError, URLError, HTTPError, json.JSONDecodeError, ValueError):
            return heuristic_result

        return heuristic_result

    def _request_llm_response(
        self,
        board: Board,
        candidates: list[_MoveCandidate],
    ) -> str:
        payload = {
            "model": self._model or self.DEFAULT_MODEL,
            "instructions": (
                "You are a 2048 assistant. "
                "Choose the best move from the provided candidates. "
                "Return JSON only with keys move and explanation. "
                "Move must be one of up, down, left, or right, and it must match a provided candidate. "
                "Explanation must be one short sentence."
            ),
            "input": (
                f"Current board: {json.dumps(board)}\n"
                f"Candidates: {json.dumps(self._serialize_candidates(candidates))}\n"
                "Suggest the best next move. "
                "Prefer moves that keep empty cells, create merge opportunities, "
                "and avoid blocking high-value tiles."
            ),
        }
        request = Request(
            url=self._responses_url(),
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with urlopen(request, timeout=self.REQUEST_TIMEOUT_SECONDS) as response:
            if response.status != 200:
                raise ValueError("LLM request failed.")

            response_body = json.loads(response.read().decode("utf-8"))

        return self._extract_response_text(response_body)

    def _responses_url(self) -> str:
        base_url = (self._base_url or self.DEFAULT_BASE_URL).rstrip("/")
        if base_url.endswith("/responses"):
            return base_url
        return f"{base_url}/responses"

    def _extract_response_text(self, response_body: dict) -> str:
        output_text = response_body.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        for item in response_body.get("output", []):
            if item.get("type") != "message":
                continue

            for content in item.get("content", []):
                if content.get("type") != "output_text":
                    continue
                text = content.get("text")
                if isinstance(text, str) and text.strip():
                    return text.strip()

        raise ValueError("LLM response did not contain output text.")

    def _parse_response_text(
        self,
        response_text: str,
        board: Board,
        candidates: list[_MoveCandidate],
    ) -> SuggestionResult | None:
        payload = self._parse_json_object(response_text)
        move_value = payload.get("move")
        if not isinstance(move_value, str):
            return None

        try:
            move = MoveDirection(move_value.strip().lower())
        except ValueError:
            return None

        candidate = next(
            (candidate for candidate in candidates if candidate.move == move),
            None,
        )
        if candidate is None:
            return None

        explanation = payload.get("explanation")
        if isinstance(explanation, str) and explanation.strip():
            explanation = self._trim_to_one_sentence(explanation)
        else:
            explanation = self._heuristic_provider.explanation_for_move(board, move)

        return SuggestionResult(
            move=move,
            confidence=None,
            explanation=explanation,
        )

    def _serialize_candidates(
        self,
        candidates: list[_MoveCandidate],
    ) -> list[dict[str, object]]:
        return [
            {
                "move": candidate.move.value,
                "score_gain": candidate.score_gain,
                "empty_cells": candidate.empty_cells,
                "board": candidate.board,
            }
            for candidate in candidates
        ]

    def _parse_json_object(self, completion: str) -> dict:
        try:
            payload = json.loads(completion)
        except json.JSONDecodeError:
            start_index = completion.find("{")
            if start_index == -1:
                raise
            payload, _ = json.JSONDecoder().raw_decode(completion[start_index:])

        if not isinstance(payload, dict):
            raise ValueError("LLM response was not a JSON object.")

        return payload

    def _trim_to_one_sentence(self, explanation: str) -> str:
        normalized = " ".join(explanation.split())
        match = re.search(r"[.!?](?:\s|$)", normalized)
        if match:
            return normalized[: match.end()].strip()
        return normalized


def create_suggestion_provider(
    settings: Settings,
    engine: GameEngine,
) -> SuggestionProvider:
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider_name = settings.ai_provider.lower()

    if provider_name == "llm":
        llm_provider = LLMSuggestionProvider(
            heuristic_provider=heuristic_provider,
            engine=engine,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_model,
        )
        if llm_provider.is_available:
            return llm_provider

    return heuristic_provider
