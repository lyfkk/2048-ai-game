from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.application.models import SuggestionResult
from app.config import Settings
from app.domain.engine import GameEngine
from app.domain.models import Board, MoveDirection


class SuggestionProvider(Protocol):
    def suggest(self, board: Board) -> SuggestionResult:
        """Return the recommended move for the given board."""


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
    move: MoveDirection
    score: float
    merge_score: int
    empty_cells: int


class HeuristicSuggestionProvider:
    def __init__(
        self,
        engine: GameEngine,
        evaluator: BoardEvaluator | None = None,
    ) -> None:
        self._engine = engine
        self._evaluator = evaluator or BoardEvaluator()

    def suggest(self, board: Board) -> SuggestionResult:
        candidates = self._score_moves(board)

        if not candidates:
            return SuggestionResult(
                move=MoveDirection.LEFT,
                confidence=0.0,
                explanation="No valid moves remain; returning a deterministic default.",
            )

        best_candidate = max(candidates, key=lambda candidate: candidate.score)
        confidence = self._confidence(candidates, best_candidate)
        explanation = (
            f"Heuristic selection favored {best_candidate.move.value} because it preserves "
            f"{best_candidate.empty_cells} empty cells and gains {best_candidate.merge_score} merge score."
        )

        return SuggestionResult(
            move=best_candidate.move,
            confidence=confidence,
            explanation=explanation,
        )

    def _score_moves(self, board: Board) -> list[_ScoredSuggestion]:
        scored_moves: list[_ScoredSuggestion] = []

        for direction in MoveDirection:
            simulated_result = self._engine.simulate_move(
                board=board,
                direction=direction,
                current_score=0,
            )
            if not simulated_result.changed:
                continue

            evaluated_score = self._evaluator.evaluate(simulated_result.board)
            total_score = evaluated_score + (simulated_result.score * 10.0)
            empty_cells = sum(
                1
                for row in simulated_result.board
                for value in row
                if value is None
            )
            scored_moves.append(
                _ScoredSuggestion(
                    move=direction,
                    score=total_score,
                    merge_score=simulated_result.score,
                    empty_cells=empty_cells,
                )
            )

        return scored_moves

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


class LLMSuggestionProvider:
    def __init__(
        self,
        heuristic_provider: HeuristicSuggestionProvider,
        api_key: str | None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        self._heuristic_provider = heuristic_provider
        self._api_key = api_key
        self._base_url = base_url
        self._model = model

    @property
    def is_available(self) -> bool:
        return bool(self._api_key)

    def suggest(self, board: Board) -> SuggestionResult:
        heuristic_result = self._heuristic_provider.suggest(board)

        if not self.is_available:
            return heuristic_result

        model_name = self._model or "configured LLM"
        explanation = (
            f"LLM provider is configured for {model_name}, but external prompting is not wired yet. "
            f"Returning the heuristic suggestion as a safe fallback."
        )
        return SuggestionResult(
            move=heuristic_result.move,
            confidence=heuristic_result.confidence,
            explanation=explanation,
        )


def create_suggestion_provider(
    settings: Settings,
    engine: GameEngine,
) -> SuggestionProvider:
    heuristic_provider = HeuristicSuggestionProvider(engine=engine)
    provider_name = settings.ai_provider.lower()

    if provider_name == "llm":
        llm_provider = LLMSuggestionProvider(
            heuristic_provider=heuristic_provider,
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            model=settings.openai_model,
        )
        if llm_provider.is_available:
            return llm_provider

    return heuristic_provider
