from app.domain import GameEngine, GameStatus, MoveDirection
from app.domain.engine import merge_line
from app.domain.models import Board


def no_spawn(current_board: Board, value: int | None = None) -> Board:
    return current_board


def test_merge_line_merges_single_pair_and_pads() -> None:
    merged, score = merge_line([2, 2, None, None])

    assert merged == [4, None, None, None]
    assert score == 4


def test_merge_line_merges_once_per_pair_without_double_merge() -> None:
    merged, score = merge_line([2, 2, 2, None])

    assert merged == [4, 2, None, None]
    assert score == 4


def test_merge_line_handles_multiple_pairs_without_chain_merging() -> None:
    merged, score = merge_line([2, 2, 2, 2])

    assert merged == [4, 4, None, None]
    assert score == 8


def test_merge_line_compacts_before_merging_mixed_values() -> None:
    merged, score = merge_line([2, None, 2, 2])

    assert merged == [4, 2, None, None]
    assert score == 4


def test_merge_line_compacts_before_merging_separated_pair() -> None:
    merged, score = merge_line([None, 2, None, 2])

    assert merged == [4, None, None, None]
    assert score == 4


def test_move_left_merges_rows_correctly(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [2, 2, 2, None],
        [None, None, None, None],
    ]
    monkeypatch.setattr(engine, "spawn_tile", no_spawn)

    result = engine.move(board, MoveDirection.LEFT, current_score=0)

    assert result.board == [
        [4, None, None, None],
        [8, None, None, None],
        [4, 2, None, None],
        [None, None, None, None],
    ]
    assert result.score == 16
    assert result.changed is True
    assert result.status == GameStatus.IN_PROGRESS


def test_move_right_merges_rows_correctly(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [2, 2, 2, None],
        [None, None, None, None],
    ]
    monkeypatch.setattr(engine, "spawn_tile", no_spawn)

    result = engine.move(board, MoveDirection.RIGHT, current_score=5)

    assert result.board == [
        [None, None, None, 4],
        [None, None, None, 8],
        [None, None, 2, 4],
        [None, None, None, None],
    ]
    assert result.score == 21
    assert result.changed is True


def test_move_up_merges_columns_correctly(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [2, 2, None, None],
        [None, 2, 2, None],
        [None, None, 2, None],
    ]
    monkeypatch.setattr(engine, "spawn_tile", no_spawn)

    result = engine.move(board, MoveDirection.UP, current_score=0)

    assert result.board == [
        [4, 4, 4, None],
        [None, None, 2, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    assert result.score == 12
    assert result.changed is True


def test_move_down_merges_columns_correctly(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [2, 2, None, None],
        [None, 2, 2, None],
        [None, None, 2, None],
    ]
    monkeypatch.setattr(engine, "spawn_tile", no_spawn)

    result = engine.move(board, MoveDirection.DOWN, current_score=0)

    assert result.board == [
        [None, None, None, None],
        [None, None, None, None],
        [None, None, 2, None],
        [4, 4, 4, None],
    ]
    assert result.score == 12
    assert result.changed is True


def test_invalid_move_does_not_spawn_tile(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, None, None],
        [4, None, None, None],
        [8, None, None, None],
        [16, None, None, None],
    ]
    spawn_called = False

    def tracking_spawn(current_board: Board, value: int | None = None) -> Board:
        nonlocal spawn_called
        spawn_called = True
        return current_board

    monkeypatch.setattr(engine, "spawn_tile", tracking_spawn)

    result = engine.move(board, MoveDirection.LEFT, current_score=10)

    assert result.board == board
    assert result.score == 10
    assert result.changed is False
    assert spawn_called is False


def test_move_spawns_tile_only_when_board_changes(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [None, 2, None, None],
        [None, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    spawned_board: Board = [
        [2, None, None, None],
        [4, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    spawn_calls = 0

    def tracking_spawn(current_board: Board, value: int | None = None) -> Board:
        nonlocal spawn_calls
        spawn_calls += 1
        assert current_board == [
            [2, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
            [None, None, None, None],
        ]
        return spawned_board

    monkeypatch.setattr(engine, "spawn_tile", tracking_spawn)

    result = engine.move(board, MoveDirection.LEFT, current_score=0)

    assert spawn_calls == 1
    assert result.changed is True
    assert result.board == spawned_board


def test_move_does_not_mutate_input_board(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    original_board = [row.copy() for row in board]
    monkeypatch.setattr(engine, "spawn_tile", no_spawn)

    _ = engine.move(board, MoveDirection.LEFT, current_score=0)

    assert board == original_board


def test_simulate_move_skips_spawn_and_does_not_mutate_input_board(monkeypatch) -> None:
    engine = GameEngine()
    board: Board = [
        [2, None, 2, None],
        [4, 4, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    original_board = [row.copy() for row in board]
    spawn_called = False

    def tracking_spawn(current_board: Board, value: int | None = None) -> Board:
        nonlocal spawn_called
        spawn_called = True
        return current_board

    monkeypatch.setattr(engine, "spawn_tile", tracking_spawn)

    result = engine.simulate_move(board, MoveDirection.LEFT, current_score=10)

    assert spawn_called is False
    assert result.board == [
        [4, None, None, None],
        [8, None, None, None],
        [None, None, None, None],
        [None, None, None, None],
    ]
    assert result.score == 22
    assert result.changed is True
    assert result.status == GameStatus.IN_PROGRESS
    assert board == original_board


def test_evaluate_status_detects_winning_board() -> None:
    engine = GameEngine()
    board: Board = [
        [2048, 2, 4, 8],
        [16, 32, 64, 128],
        [256, 512, 1024, 2],
        [4, 8, 16, 32],
    ]

    assert engine.evaluate_status(board) == GameStatus.WON


def test_evaluate_status_is_in_progress_when_board_has_empty_cells() -> None:
    engine = GameEngine()
    board: Board = [
        [2, 4, 2, 4],
        [4, None, 4, 2],
        [2, 4, 2, 4],
        [4, 2, 4, 2],
    ]

    assert engine.evaluate_status(board) == GameStatus.IN_PROGRESS


def test_evaluate_status_is_in_progress_when_full_board_has_valid_merge() -> None:
    engine = GameEngine()
    board: Board = [
        [2, 4, 2, 4],
        [4, 2, 4, 2],
        [2, 4, 2, 4],
        [4, 2, 2, 4],
    ]

    assert engine.evaluate_status(board) == GameStatus.IN_PROGRESS


def test_evaluate_status_detects_lost_board() -> None:
    engine = GameEngine()
    board: Board = [
        [2, 4, 2, 4],
        [4, 2, 4, 2],
        [2, 4, 2, 4],
        [4, 2, 4, 2],
    ]

    assert engine.evaluate_status(board) == GameStatus.LOST


def test_spawn_tile_returns_same_board_when_board_is_full() -> None:
    engine = GameEngine()
    board: Board = [
        [2, 4, 2, 4],
        [4, 2, 4, 2],
        [2, 4, 2, 4],
        [4, 2, 4, 2],
    ]

    result = engine.spawn_tile(board)

    assert result == board


def test_spawn_tile_places_explicit_value_only_in_empty_cell() -> None:
    engine = GameEngine()
    board: Board = [
        [2, 8, 16, 32],
        [64, 128, None, 512],
        [1024, 2, 8, 16],
        [32, 64, 128, 256],
    ]

    result = engine.spawn_tile(board, value=4)

    assert result[1][2] == 4
    assert result != board
    assert board[1][2] is None

    for row_index, row in enumerate(board):
        for column_index, value in enumerate(row):
            if (row_index, column_index) == (1, 2):
                continue
            assert result[row_index][column_index] == value


def test_create_initial_board_starts_with_exactly_two_tiles_of_value_two() -> None:
    engine = GameEngine()

    board = engine.create_initial_board()

    assert len(board) == 4
    assert all(len(row) == 4 for row in board)

    populated_values = [value for row in board for value in row if value is not None]
    assert len(populated_values) == 2
    assert all(value == 2 for value in populated_values)
