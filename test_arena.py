import json
import math
from concurrent.futures import Future
from types import SimpleNamespace
from unittest.mock import Mock

import chess
import pygame
import pytest

import Arena3D as scene
import ChessArena as arena
from translations import shaped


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
        "options": dict(arena.options, sound=False),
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


@pytest.mark.parametrize(
    "language, expected",
    [("en", "SETTINGS"), ("ru", "НАСТРОЙКИ"), ("ar", "الإعدادات")],
)
def test_translation(monkeypatch, language, expected):
    monkeypatch.setitem(arena.options, "language", language)
    assert arena.tr("SETTINGS") == expected
    assert arena.tr("Unknown key") == "Unknown key"


def test_arabic_shaping():
    assert shaped("English 123") == "English 123"
    assert shaped("العربية") != "العربية"
    assert "15" in shaped("الدقائق: 15")


def test_search_rejects_invalid_arguments(monkeypatch):
    board = chess.Board()
    original = board.fen(), list(board.move_stack)
    with pytest.raises(ValueError):
        arena.minimax(board, -1, -math.inf, math.inf)
    with pytest.raises(ValueError):
        arena.computer_move(board, "Unknown")
    monkeypatch.setattr(arena, "evaluate", Mock(side_effect=RuntimeError))
    with pytest.raises(RuntimeError):
        arena.minimax(board, 1, -math.inf, math.inf)
    assert (board.fen(), list(board.move_stack)) == original


def test_computer_result(monkeypatch):
    board = chess.Board()
    move = chess.Move.from_uci("e2e4")
    monkeypatch.setattr(arena, "notice", "")
    future = Future()
    future.set_result(move)
    assert arena.computer_result(future, board) == move
    illegal = Future()
    illegal.set_result(chess.Move.from_uci("e2e5"))
    assert arena.computer_result(illegal, board) in board.legal_moves
    failed = Future()
    failed.set_exception(RuntimeError("Search error"))
    assert arena.computer_result(failed, board) in board.legal_moves
    assert arena.notice == "Computer search failed"
    terminal = chess.Board("7k/6Q1/6K1/8/8/8/8/8 b - - 0 1")
    empty = Future()
    empty.set_result(None)
    assert arena.computer_result(empty, terminal) is None


def test_castling(match):
    match.mode = "two"
    move = chess.Move.from_uci("e1g1")
    original = match.board.fen()
    match.make_move(move)
    assert match.board.fen() == original
    match.board = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    match.make_move(move)
    assert match.board.piece_at(chess.G1) == chess.Piece(chess.KING, True)
    assert match.board.piece_at(chess.F1) == chess.Piece(chess.ROOK, True)


def test_en_passant(match):
    for uci in ("e2e4", "a7a6", "e4e5"):
        match.make_move(chess.Move.from_uci(uci))
    match.make_move(chess.Move.from_uci("d7d5"))
    invalid = chess.Move.from_uci("e5f6")
    before = match.board.fen()
    match.make_move(invalid)
    assert match.board.fen() == before
    match.make_move(chess.Move.from_uci("e5d6"))
    assert match.board.piece_at(chess.D5) is None
    assert match.captures[-1] == chess.Piece(chess.PAWN, False)


@pytest.mark.parametrize("piece", ["q", "r", "b", "n"])
def test_promotion(match, piece):
    match.board = chess.Board("7k/P7/8/8/8/8/8/7K w - - 0 1")
    original = match.board.fen()
    match.make_move(chess.Move.from_uci("a7a8"))
    assert match.board.fen() == original
    match.make_move(chess.Move.from_uci("a7a8" + piece))
    assert match.board.piece_at(chess.A8) == chess.Piece.from_symbol(
        piece.upper()
    )


def test_game_outcomes(match):
    match.mode = "two"
    for move in ("f2f3", "e7e5", "g2g4"):
        match.make_move(chess.Move.from_uci(move))
        assert match.result is None
    match.make_move(chess.Move.from_uci("d8h4"))
    assert match.result == (chess.BLACK, "CHECKMATE")
    assert match.stats["Black wins"] == 1
    match.board = chess.Board("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
    match.result = None
    match.make_move(chess.Move.from_uci("f7e6"))
    assert match.board.is_stalemate()
    assert match.result == (None, "")
    assert match.stats["Local draws"] == 1


def test_undo_move(match):
    original = match.board.fen()
    match.undo_move()
    assert match.board.fen() == original
    match.make_move(chess.Move.from_uci("e2e4"))
    match.make_move(chess.Move.from_uci("e7e5"))
    match.undo_move()
    assert match.board.fen() == original
    assert match.history == []
    assert match.captures == []
    assert match.times == [300, 300]
    match.make_move(chess.Move.from_uci("e2e4"))
    match.result = (chess.WHITE, "")
    before = match.board.fen()
    match.undo_move()
    assert match.board.fen() == before


def test_reset_game(match):
    match.make_move(chess.Move.from_uci("e2e4"))
    match.options["color"] = "Black"
    match.options["minutes"] = 15
    match.reset_game()
    assert match.board.fen() == chess.Board().fen()
    assert match.human == chess.BLACK
    assert match.times == [900, 900]
    assert match.history == []
    match.options["color"] = "White"
    match.reset_game(False)
    assert match.human == chess.BLACK


@pytest.fixture
def saved_settings(monkeypatch, tmp_path):
    path = tmp_path / "arena settings.json"
    monkeypatch.setattr(arena, "DATA", path)
    monkeypatch.setattr(arena, "options", dict(arena.options))
    monkeypatch.setattr(arena, "stats", dict.fromkeys(arena.stats, 0))
    monkeypatch.setattr(arena, "load_failed", False)
    monkeypatch.setattr(arena, "save_failed", False)
    return path


def test_save_data(saved_settings, monkeypatch):
    arena.options["language"] = "ar"
    arena.stats["Wins"] = 3
    assert arena.save_data() is True
    content = saved_settings.read_text(encoding="utf-8")
    assert json.loads(content)["settings"]["language"] == "ar"
    assert json.loads(content)["stats"]["Wins"] == 3
    arena.options["language"] = object()
    assert arena.save_data() is False
    assert arena.save_failed
    assert saved_settings.read_text(encoding="utf-8") == content
    assert list(saved_settings.parent.iterdir()) == [saved_settings]
    monkeypatch.setattr(arena, "DATA", saved_settings / "invalid.json")
    assert arena.save_data() is False


def test_load_data(saved_settings):
    assert arena.load_data() is True
    saved_settings.write_text(
        json.dumps(
            {
                "settings": {"language": "ar", "minutes": 15},
                "stats": {"Wins": 4},
            }
        ),
        encoding="utf-8",
    )
    assert arena.load_data() is True
    assert arena.options["language"] == "ar"
    assert arena.options["minutes"] == 15
    assert arena.stats["Wins"] == 4
    saved_settings.write_text(
        '{"settings": {"minutes": -5}, "stats": {"Wins": -9}}',
        encoding="utf-8",
    )
    assert arena.load_data() is True
    assert arena.options["minutes"] == 15
    assert arena.stats["Wins"] == 4
    for invalid in ("{broken", "[]", '{"settings": null}'):
        saved_settings.write_text(invalid, encoding="utf-8")
        assert arena.load_data() is False
        assert arena.load_failed


@pytest.mark.parametrize("angle", [53, 65])
def test_projection(monkeypatch, angle):
    monkeypatch.setattr(scene, "ANGLE", angle)
    assert scene.ground(scene.project(2.5, 6.5)) == pytest.approx((2.5, 6.5))
    assert scene.ground(scene.project(-1, 9)) == pytest.approx((-1, 9))
    assert scene.project(2, 3, 1)[1] < scene.project(2, 3)[1]


@pytest.mark.parametrize("symbol", list("KQRBNPkqrbnp"))
def test_piece_model(symbol):
    faces = scene.model(symbol)
    assert len(faces) > 0
    assert all(len(vertices) >= 3 for vertices, _ in faces)
    assert scene.model(symbol) is faces
    with pytest.raises(ValueError):
        scene.model("?")


def test_piece_hit():
    assert scene.hit_piece("P", 100, 100, 100, 100)
    assert not scene.hit_piece("P", 0, 0, 100, 100)


def test_animation_pose():
    assert arena.animation_pose(-1) == (0, 0)
    progress, lift = arena.animation_pose(0.5)
    assert progress == pytest.approx(0.5)
    assert lift == pytest.approx(36)
    assert arena.animation_pose(2) == (1, 0)


def test_console_startup(monkeypatch, saved_settings):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    monkeypatch.setattr(arena, "page", "menu")
    monkeypatch.setattr(arena, "COVER", saved_settings.parent / "missing.png")
    monkeypatch.setattr(
        pygame.event, "get", lambda: [pygame.event.Event(pygame.QUIT)]
    )
    args = ["--data", str(saved_settings), "--cover", str(arena.COVER)]
    assert arena.main(args) == 0
    assert saved_settings.exists()
    assert not pygame.get_init()
    monkeypatch.setattr(arena, "display", Mock(side_effect=pygame.error))
    assert arena.main(args) == 1
    assert not pygame.get_init()
