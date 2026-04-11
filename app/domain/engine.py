from __future__ import annotations

import random

from app.domain.models import Board, GameStatus, Line, MoveDirection, MoveResult


def clone_board(board: Board) -> Board:
    return [row.copy() for row in board]


def transpose(board: Board) -> Board:
    return [list(column) for column in zip(*board)]


def reverse_rows(board: Board) -> Board:
    return [list(reversed(row)) for row in board]


def merge_line(line: Line) -> tuple[Line, int]:
    compacted = [value for value in line if value is not None]
    merged: Line = []
    gained_score = 0
    index = 0

    while index < len(compacted):
        current = compacted[index]
        next_index = index + 1

        if next_index < len(compacted) and compacted[next_index] == current:
            merged_value = current * 2
            merged.append(merged_value)
            gained_score += merged_value
            index += 2
            continue

        merged.append(current)
        index += 1

    padding = [None] * (len(line) - len(merged))
    return merged + padding, gained_score


class GameEngine:
    BOARD_SIZE = 4
    WINNING_TILE = 2048
    INITIAL_TILE_COUNT_RANGE = (2, 4)
    DEFAULT_SPAWN_VALUE = 2
    HIGH_VALUE_TILE = 4
    HIGH_VALUE_TILE_PROBABILITY = 0.1

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def create_initial_board(self) -> Board:
        board = self._empty_board()
        tile_count = self._rng.randint(*self.INITIAL_TILE_COUNT_RANGE)

        for _ in range(tile_count):
            board = self.spawn_tile(board, value=self.DEFAULT_SPAWN_VALUE)

        return board

    def move(
        self,
        board: Board,
        direction: MoveDirection,
        current_score: int,
    ) -> MoveResult:
        moved_board, gained_score = self._move_without_spawn(board, direction)
        changed = moved_board != board
        next_board = self.spawn_tile(moved_board) if changed else clone_board(moved_board)
        status = self.evaluate_status(next_board)

        return MoveResult(
            board=next_board,
            score=current_score + gained_score,
            changed=changed,
            status=status,
        )

    def simulate_move(
        self,
        board: Board,
        direction: MoveDirection,
        current_score: int,
    ) -> MoveResult:
        moved_board, gained_score = self._move_without_spawn(board, direction)
        return MoveResult(
            board=moved_board,
            score=current_score + gained_score,
            changed=moved_board != board,
            status=self.evaluate_status(moved_board),
        )

    def spawn_tile(self, board: Board, value: int | None = None) -> Board:
        empty_cells = self._empty_cells(board)
        next_board = clone_board(board)

        if not empty_cells:
            return next_board

        row_index, column_index = self._rng.choice(empty_cells)
        next_board[row_index][column_index] = (
            value if value is not None else self._random_tile_value()
        )
        return next_board

    def evaluate_status(self, board: Board) -> GameStatus:
        if self._has_winning_tile(board):
            return GameStatus.WON

        if self._has_empty_cells(board) or self._has_adjacent_match(board):
            return GameStatus.IN_PROGRESS

        return GameStatus.LOST

    def _move_without_spawn(
        self,
        board: Board,
        direction: MoveDirection,
    ) -> tuple[Board, int]:
        working_board = clone_board(board)

        if direction in {MoveDirection.UP, MoveDirection.DOWN}:
            working_board = transpose(working_board)

        if direction in {MoveDirection.RIGHT, MoveDirection.DOWN}:
            working_board = reverse_rows(working_board)

        moved_board, gained_score = self._merge_left(working_board)

        if direction in {MoveDirection.RIGHT, MoveDirection.DOWN}:
            moved_board = reverse_rows(moved_board)

        if direction in {MoveDirection.UP, MoveDirection.DOWN}:
            moved_board = transpose(moved_board)

        return moved_board, gained_score

    def _merge_left(self, board: Board) -> tuple[Board, int]:
        merged_board: Board = []
        total_score = 0

        for row in board:
            merged_row, gained_score = merge_line(row)
            merged_board.append(merged_row)
            total_score += gained_score

        return merged_board, total_score

    def _empty_board(self) -> Board:
        return [[None for _ in range(self.BOARD_SIZE)] for _ in range(self.BOARD_SIZE)]

    def _random_tile_value(self) -> int:
        if self._rng.random() < self.HIGH_VALUE_TILE_PROBABILITY:
            return self.HIGH_VALUE_TILE
        return self.DEFAULT_SPAWN_VALUE

    def _empty_cells(self, board: Board) -> list[tuple[int, int]]:
        cells: list[tuple[int, int]] = []

        for row_index, row in enumerate(board):
            for column_index, value in enumerate(row):
                if value is None:
                    cells.append((row_index, column_index))

        return cells

    def _has_empty_cells(self, board: Board) -> bool:
        return any(value is None for row in board for value in row)

    def _has_winning_tile(self, board: Board) -> bool:
        return any(value == self.WINNING_TILE for row in board for value in row)

    def _has_adjacent_match(self, board: Board) -> bool:
        for row in board:
            for left, right in zip(row, row[1:]):
                if left is not None and left == right:
                    return True

        for column in transpose(board):
            for top, bottom in zip(column, column[1:]):
                if top is not None and top == bottom:
                    return True

        return False
