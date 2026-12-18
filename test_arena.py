import math
from types import SimpleNamespace
from unittest.mock import Mock

import chess
import pytest

import ChessArena as arena


@pytest.fixture
def match(monkeypatch):
    state = {
        "board": chess.Board(),
        "page": "game",
        "mode": "single",
        "human": chess.WHITE,
        "selected": None,
        "promotion": [],
        "result": None,
        "job": None,
        "history": [],
        "captures": [],
        "snapshots": [],
        "times": [300.0, 300.0],
        "last_tick": 100.0,
        "time": SimpleNamespace(monotonic=Mock(return_value=100.0)),
        "options": {"sound": False},
        "sound": None,
        "stats": dict.fromkeys(arena.stats, 0),
        "save_data": Mock(),
    }
    for key, value in state.items():
        monkeypatch.setattr(arena, key, value)
    return arena


def test_evaluate():
    board = chess.Board()
    assert arena.evaluate(board) == 0
    board.remove_piece_at(chess.D8)
    assert arena.evaluate(board) == 900
    board.remove_piece_at(chess.D1)
    assert arena.evaluate(board) == 0
    board.remove_piece_at(chess.A1)
    assert arena.evaluate(board) == -500


def test_minimax():
    board = chess.Board()
    assert arena.minimax(board, 0, -math.inf, math.inf) == 0
    before = board.fen(), list(board.move_stack)
    arena.minimax(board, 2, -math.inf, math.inf)
    assert (board.fen(), list(board.move_stack)) == before

    for move in ("f2f3", "e7e5", "g2g4", "d8h4"):
        board.push_uci(move)
    assert board.is_checkmate()
    assert arena.minimax(board, 2, -math.inf, math.inf) < -90000

    board = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
    assert board.is_checkmate()
    assert arena.minimax(board, 2, -math.inf, math.inf) > 90000

    board = chess.Board("7k/8/6K1/8/8/8/8/8 w - - 0 1")
    assert arena.minimax(board, 2, -math.inf, math.inf) == 0


@pytest.mark.parametrize("level", ["Easy", "Medium", "Hard"])
@pytest.mark.parametrize("side", [chess.WHITE, chess.BLACK])
def test_computer_move(level, side):
    board = chess.Board()
    if side == chess.BLACK:
        board.push_uci("e2e4")
    before = board.fen(), list(board.move_stack)
    assert arena.computer_move(board, level) in board.legal_moves
    assert (board.fen(), list(board.move_stack)) == before

    mate = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
    assert arena.computer_move(mate, level) is None


def test_make_move(match):
    board = match.board
    before = board.fen()
    match.make_move(chess.Move.from_uci("e2e5"))
    assert board.fen() == before
    assert match.history == []

    for move in ("e2e4", "d7d5", "e4d5"):
        match.make_move(chess.Move.from_uci(move))
    assert match.history == ["e4", "d5", "exd5"]
    assert board.piece_at(chess.D5) == chess.Piece(chess.PAWN, chess.WHITE)
    assert match.captures[-1] == chess.Piece(chess.PAWN, chess.BLACK)

    match.result = (chess.WHITE, "")
    before = board.fen()
    match.make_move(chess.Move.from_uci("d8d5"))
    assert board.fen() == before
    assert len(match.history) == 3


def test_advance_clock(match):
    tick = match.time.monotonic
    tick.return_value = 105.0
    match.advance_clock()
    assert match.times == [300.0, 295.0]

    match.board.push_uci("e2e4")
    tick.return_value = 108.0
    match.advance_clock()
    assert match.times == [297.0, 295.0]

    tick.return_value = 405.0
    match.advance_clock()
    assert match.result == (chess.WHITE, "Time out")
    assert match.stats["Wins"] == 1

    tick.return_value = 410.0
    match.advance_clock()
    assert match.stats["Wins"] == 1
    match.save_data.assert_called_once()


def test_clock_in_menu(match):
    match.page = "menu"
    match.time.monotonic.return_value = 110.0
    match.advance_clock()
    assert match.times == [300.0, 300.0]
    assert match.result is None


def test_timeout_draw(match):
    match.board = chess.Board("7k/8/6K1/8/8/8/8/R7 w - - 0 1")
    match.time.monotonic.return_value = 400.0
    match.advance_clock()
    assert match.result == (None, "Time out")
    assert match.stats["Draws"] == 1
