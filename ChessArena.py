"""JARWAN ARENA: local and single-player chess.

Attributes:
    ROOT (Path): Default directory containing the application.
    DATA (Path): Configurable settings and statistics file.
    COVER (Path): Configurable optional splash image.
    LOG (logging.Logger): Exception and diagnostic logger.
    options (dict): Current language, time, color and display settings.
    stats (dict): Saved counts of wins, losses and draws.
    choices (dict): Valid values for each setting.
    load_failed (bool): Whether the saved data could not be read.
    save_failed (bool): Whether writing the saved data failed.
    notice (str): Latest recoverable runtime error message key.
    W (int): Window width in pixels.
    H (int): Window height in pixels.
    SIZE (int): Nominal board square size.
    BX (int): Board left coordinate.
    BY (int): Nominal board top coordinate.
    BG (tuple): Background color.
    BLUE (tuple): Accent color.
    PANEL (tuple): Panel background color.
    WHITE (tuple): Primary text color.
    GRAY (tuple): Secondary text color.
    GREEN (tuple): Legal move color.
    GOLD (tuple): Selection color.
    RED (tuple): Error and check color.
    THEMES (dict): Light and dark square colors by board theme.
    SYMBOL (dict): Chess symbol by lowercase piece letter.
    sound (pygame.mixer.Sound or None): Optional move sound.
    screen (pygame.Surface or None): Current display surface.
    title (pygame.font.Font or None): Heading font.
    normal (pygame.font.Font or None): Button and interface font.
    small (pygame.font.Font or None): Secondary text font.
    pieces (pygame.font.Font or None): Large chess-symbol font.
    mini (pygame.font.Font or None): Small chess-symbol font.
    VALUES (dict): Material scores by chess piece type.
    board (chess.Board): Current chess position.
    page (str): Active menu or game page.
    mode (str): Local two-player or computer mode.
    difficulty (str): Computer difficulty level.
    human (bool): Player color, also used for board orientation.
    selected (int or None): Selected chess square.
    promotion (list): Available pawn promotion moves.
    result (tuple or None): Winner and reason after the game ends.
    job (Future or None): Current background computer search.
    history (list): Recorded moves in standard algebraic notation.
    captures (list): Captured piece or None for each move.
    snapshots (list): Clock values before each move.
    times (list): Remaining seconds, indexed by chess color.
    last_tick (float): Monotonic time of the last clock update.
    animation (tuple or None): Active move, start time, pieces and origin.
    job_started (float): Monotonic time at search submission.
    drag (tuple or None): Dragged square, starting position and motion flag.
    MOVE_SECONDS (float): Seconds per move animation.
    THINK_SECONDS (float): Minimum visible computer thinking time.
"""

import argparse
import json
import logging
import math
import random
import time
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

import chess
import pygame

import Arena3D as scene
from translations import LANGUAGES, TRANSLATIONS, shaped, translate

LOG = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "arena_data.json"
COVER = ROOT / "cover.png"
options = {
    "language": "en",
    "minutes": 10,
    "color": "White",
    "theme": "Cyber Blue",
    "sound": True,
    "fullscreen": False,
}
stats = dict.fromkeys(
    ("Wins", "Losses", "Draws", "White wins", "Black wins", "Local draws"), 0
)
choices = {
    "language": list(LANGUAGES),
    "minutes": [5, 10, 15],
    "color": ["White", "Black", "Random"],
    "theme": ["Cyber Blue", "Classic Green", "Royal Gold"],
}
choices.update(sound=[True, False], fullscreen=[False, True])


load_failed = False
save_failed = False
notice = ""


def load_data():
    """Load saved settings and statistics; validate the settings.

    Returns:
        bool: True if data was loaded or no save exists, otherwise False.
    """
    global load_failed
    load_failed = False
    try:
        saved = json.loads(DATA.read_text(encoding="utf-8"))
        settings = saved.get("settings", {})
        counts = saved.get("stats", {})
        if not isinstance(settings, dict) or not isinstance(counts, dict):
            raise ValueError("Invalid settings or statistics structure")
        for key, default in options.copy().items():
            value = settings.get(key, default)
            if type(value) is type(default) and value in choices[key]:
                options[key] = value
        for key in stats:
            value = counts.get(key, 0)
            if type(value) is int and value >= 0:
                stats[key] = value
    except FileNotFoundError:
        return True
    except (OSError, ValueError, AttributeError, TypeError) as error:
        LOG.warning("Could not load %s: %s", DATA, error)
        load_failed = True
    return not load_failed


def tr(key):
    """Translate text into the selected language.

    Args:
        key (str): Interface text or translation key.

    Returns:
        str: Translated text or the original key.
    """
    return translate(key, options["language"])


def save_data():
    """Save settings and statistics using a temporary sibling file.

    Returns:
        bool: True on success, otherwise False.
    """
    global save_failed
    temp = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=DATA.parent, delete=False
        ) as stream:
            temp = Path(stream.name)
            json.dump(
                {"settings": options, "stats": stats},
                stream,
                ensure_ascii=False,
            )
        temp.replace(DATA)
        save_failed = False
    except (OSError, TypeError, ValueError) as error:
        LOG.warning("Could not save %s: %s", DATA, error)
        save_failed = True
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError as error:
                LOG.warning("Could not remove temporary file: %s", error)
    return not save_failed


W, H, SIZE, BX, BY = 1000, 660, 64, 44, 75
BG, BLUE, PANEL = (9, 19, 33), (98, 197, 255), (20, 39, 60)
WHITE, GRAY, GREEN, GOLD, RED = (
    (230, 240, 255),
    (155, 175, 195),
    (70, 190, 130),
    (235, 190, 70),
    (190, 65, 65),
)
THEMES = {
    "Cyber Blue": ((167, 199, 223), (49, 87, 125)),
    "Classic Green": ((238, 238, 210), (118, 150, 86)),
    "Royal Gold": ((224, 197, 142), (81, 65, 44)),
}


def display():
    """Set the game window mode and title."""
    global screen
    try:
        screen = pygame.display.set_mode(
            (W, H),
            pygame.SCALED | pygame.FULLSCREEN if options["fullscreen"] else 0,
        )
    except pygame.error as error:
        LOG.warning("Display mode failed: %s", error)
        options["fullscreen"] = False
        screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption(tr("JARWAN ARENA"))


def interface_font(size, bold=False):
    """Select an interface font.

    Args:
        size (int): Font size in pixels.
        bold (bool): Prefer bold text.

    Returns:
        pygame.font.Font: Interface font.
    """
    samples = "".join(
        shaped(value) for pair in TRANSLATIONS.values() for value in pair
    ) + shaped(LANGUAGES["ar"])
    sample = "".join(sorted(set(samples)))
    for name in ("tahoma", "segoeui", "arial", "dejavusans", "notosansarabic"):
        path = pygame.font.match_font(name, bold=bold)
        if path:
            try:
                font = pygame.font.Font(path, size)
                if all(metric is not None for metric in font.metrics(sample)):
                    return font
            except (OSError, pygame.error) as error:
                LOG.warning("Font %s could not be loaded: %s", name, error)
    return pygame.font.SysFont("arial", size, bold=bold)


SYMBOL = dict(zip("kqrbnp", "♚♛♜♝♞♟"))


def text(value, font, color, x, y, limit=900):
    """Draw centered interface text.

    Args:
        value (str): Text or translation key.
        font (pygame.font.Font): Rendering font.
        color (tuple): RGB color.
        x (int): Horizontal center.
        y (int): Vertical center.
        limit (int): Maximum width in pixels.
    """
    image = font.render(shaped(tr(value)), True, color)
    if image.get_width() > limit:
        image = pygame.transform.smoothscale(
            image,
            (
                limit,
                max(1, round(image.get_height() * limit / image.get_width())),
            ),
        )
    screen.blit(image, image.get_rect(center=(x, y)))


def button(buttons, key, label, x, y, w=360, h=46):
    """Draw and register a clickable button.

    Args:
        buttons (dict): Button rectangles.
        key (str): Button identifier.
        label (str): Button text.
        x (int): Left edge.
        y (int): Top edge.
        w (int): Width in pixels.
        h (int): Height in pixels.
    """
    rect = pygame.Rect(x, y, w, h)
    buttons[key] = rect
    pygame.draw.rect(
        screen,
        (23, 75, 118) if rect.collidepoint(pygame.mouse.get_pos()) else PANEL,
        rect,
        border_radius=8,
    )
    pygame.draw.rect(screen, BLUE, rect, 1, border_radius=8)
    text(label, normal, WHITE, rect.centerx, rect.centery, w - 16)


sound = None
screen = None
title = normal = small = pieces = mini = None


def splash():
    """Show the optional cover image.

    Returns:
        bool: True to continue, False to quit.
    """
    try:
        image = pygame.image.load(str(COVER)).convert()
    except (OSError, pygame.error) as error:
        LOG.warning("Cover unavailable: %s", error)
        return True
    scale = min(W / image.get_width(), (H - 40) / image.get_height())
    image = pygame.transform.smoothscale(
        image,
        (int(image.get_width() * scale), int(image.get_height() * scale)),
    )
    screen.fill(BG)
    screen.blit(image, image.get_rect(center=(W // 2, (H - 40) // 2)))
    text("Press any key or click", small, WHITE, W // 2, H - 20)
    pygame.display.flip()
    while True:
        event = pygame.event.wait()
        if event.type == pygame.QUIT:
            return False
        if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            return True


VALUES = {1: 100, 2: 320, 3: 330, 4: 500, 5: 900, 6: 0}


def evaluate(position):
    """Evaluate the material balance.

    Args:
        position (chess.Board): Position to evaluate.

    Returns:
        int: White material minus black material.
    """
    return sum(
        VALUES[p.piece_type] * (1 if p.color else -1)
        for p in position.piece_map().values()
    )


def minimax(position, depth, alpha, beta):
    """Search moves with minimax and alpha-beta pruning.

    Args:
        position (chess.Board): Position to search.
        depth (int): Remaining search depth in individual moves.
        alpha (float): Lower score bound.
        beta (float): Upper score bound.

    Returns:
        int or float: Best score found.

    Raises:
        ValueError: If depth is negative.
    """
    if depth < 0:
        raise ValueError("Search depth must not be negative")
    outcome = position.outcome()
    if outcome:
        return (
            0
            if outcome.winner is None
            else (100000 + depth) * (1 if outcome.winner else -1)
        )
    if depth == 0:
        return evaluate(position)
    maximizing = position.turn == chess.WHITE
    best = -math.inf if maximizing else math.inf
    for move in sorted(
        position.legal_moves, key=position.is_capture, reverse=True
    ):
        position.push(move)
        try:
            value = minimax(position, depth - 1, alpha, beta)
        finally:
            position.pop()
        if maximizing:
            best, alpha = max(best, value), max(alpha, value)
        else:
            best, beta = min(best, value), min(beta, value)
        if alpha >= beta:
            break
    return best


def computer_move(position, level):
    """Choose a legal computer move.

    Args:
        position (chess.Board): Current position.
        level (str): Easy, Medium, or Hard.

    Returns:
        chess.Move or None: Chosen move, if available.

    Raises:
        ValueError: If the difficulty level is not supported.
    """
    if level not in ("Easy", "Medium", "Hard"):
        raise ValueError("Unknown difficulty level")
    moves = list(position.legal_moves)
    if not moves:
        return None
    if level == "Easy":
        return random.choice(moves)
    random.shuffle(moves)
    moves.sort(key=position.is_capture, reverse=True)
    depth = 1 if level == "Medium" else 3
    maximizing = position.turn == chess.WHITE
    best, choice = (-math.inf if maximizing else math.inf), moves[0]
    for move in moves:
        position.push(move)
        try:
            score = minimax(
                position,
                depth - 1,
                best if maximizing else -math.inf,
                math.inf if maximizing else best,
            )
        finally:
            position.pop()
        if (maximizing and score > best) or (not maximizing and score < best):
            best, choice = score, move
    return choice


board = chess.Board()
page, mode, difficulty = "menu", "two", "Medium"
human, selected, promotion, result, job = chess.WHITE, None, [], None, None
history, captures, snapshots = [], [], []
times, last_tick = [600.0, 600.0], time.monotonic()
animation, job_started, drag = None, 0.0, None
MOVE_SECONDS, THINK_SECONDS = 1.2, 2.0


def computer_result(future, position):
    """Retrieve a legal background search result or recover from failure.

    Args:
        future (Future): Completed computer search.
        position (chess.Board): Current position, unchanged by the search.

    Returns:
        chess.Move or None: Legal move, or None if no move is possible.
    """
    global notice
    try:
        move = future.result()
        if move is None and not any(position.legal_moves):
            return None
        if move not in position.legal_moves:
            raise ValueError("Computer returned an illegal move")
        return move
    except Exception:
        LOG.exception("Computer search failed")
        notice = "Computer search failed"
        moves = list(position.legal_moves)
        return random.choice(moves) if moves else None


def discard_job():
    """Cancel the search if possible and clear its reference."""
    global job
    if job is not None:
        job.cancel()
        job = None


def reset_game(new=True):
    """Reset the board, history, and clocks.

    Args:
        new (bool): Select the player color for a new game.
    """
    global \
        human, \
        selected, \
        promotion, \
        result, \
        times, \
        last_tick, \
        animation, \
        drag
    discard_job()
    animation = drag = None
    if new:
        human = (
            chess.WHITE
            if mode == "two"
            else random.choice([True, False])
            if options["color"] == "Random"
            else options["color"] == "White"
        )
    board.reset()
    history.clear()
    captures.clear()
    snapshots.clear()
    selected, promotion, result = None, [], None
    times = [float(options["minutes"] * 60)] * 2
    last_tick = time.monotonic()


def finish(winner, reason=""):
    """End the game and save its result.

    Args:
        winner (bool or None): White, black, or draw.
        reason (str): Optional result message.
    """
    global result, selected, promotion
    if result is not None:
        return
    result, selected, promotion = (winner, reason), None, []
    discard_job()
    if mode == "single":
        key = (
            "Draws"
            if winner is None
            else "Wins"
            if winner == human
            else "Losses"
        )
    else:
        key = (
            "Local draws"
            if winner is None
            else "White wins"
            if winner
            else "Black wins"
        )
    stats[key] += 1
    save_data()


def advance_clock():
    """Update the active clock and handle timeouts."""
    global last_tick
    now = time.monotonic()
    if page == "game" and result is None:
        side = board.turn
        times[side] = max(0.0, times[side] - (now - last_tick))
        if times[side] <= 0:
            finish(
                None
                if board.has_insufficient_material(not side)
                else not side,
                "Time out",
            )
    last_tick = now


def make_move(move):
    """Apply a legal move, record it, and check the result.

    Args:
        move (chess.Move): Proposed move.
    """
    global selected, promotion
    advance_clock()
    if result is not None or move not in board.legal_moves:
        return
    snapshots.append(times.copy())
    captured = (
        chess.Piece(chess.PAWN, not board.turn)
        if board.is_en_passant(move)
        else board.piece_at(move.to_square)
    )
    captures.append(captured)
    history.append(board.san(move))
    board.push(move)
    selected, promotion = None, []
    if options["sound"] and sound:
        try:
            sound.play()
        except pygame.error as error:
            LOG.warning("Move sound unavailable: %s", error)
    outcome = board.outcome()
    if outcome:
        finish(outcome.winner, "CHECKMATE" if board.is_checkmate() else "")


def undo_move():
    """Undo the applicable moves and restore clock values."""
    global selected, promotion, times, last_tick
    if result is not None:
        return
    if mode == "single" and board.turn == human and len(history) < 2:
        return
    discard_job()
    count = 2 if mode == "single" and board.turn == human else 1
    for _ in range(min(count, len(history))):
        board.pop()
        history.pop()
        captures.pop()
        times = snapshots.pop()
    selected, promotion, last_tick = None, [], time.monotonic()


def square_at(col, row):
    """Convert displayed coordinates into a chess square.

    Args:
        col (int): Displayed column, 0 to 7.
        row (int): Displayed row, 0 to 7.

    Returns:
        int: Square index adjusted for player color.
    """
    return chess.square(col, 7 - row) if human else chess.square(7 - col, row)


def center(sq):
    """Get the screen center of a chess square.

    Args:
        sq (int): Square index.

    Returns:
        tuple: Horizontal and vertical screen coordinates.
    """
    col, row = chess.square_file(sq), 7 - chess.square_rank(sq)
    if not human:
        col, row = 7 - col, 7 - row
    return scene.center(col, row)


def pick_square(pos, drop=False):
    """Identify a square from a screen position.

    Args:
        pos (tuple): Mouse coordinates.
        drop (bool): Use board-surface selection.

    Returns:
        int or None: Selected square, if any.
    """
    col, row = map(math.floor, scene.ground(pos))
    ground = square_at(col, row) if 0 <= col < 8 and 0 <= row < 8 else None
    if drop or (
        ground is not None
        and selected is not None
        and any(
            m.from_square == selected and m.to_square == ground
            for m in board.legal_moves
        )
    ):
        return ground
    for row in range(7, -1, -1):
        for col in range(7, -1, -1):
            sq = square_at(col, row)
            piece = board.piece_at(sq)
            if piece and scene.hit_piece(
                piece.symbol(), *pos, *center(sq), 7 if sq == selected else 0
            ):
                return sq
    return ground


def start_animation(move, origin=None):
    """Prepare a legal move animation.

    Args:
        move (chess.Move): Move to animate.
        origin (tuple or None): Optional starting screen position.
    """
    global animation, selected, promotion, drag
    if (
        result is not None
        or animation is not None
        or move not in board.legal_moves
    ):
        return
    advance_clock()
    if result is not None:
        return
    moving = [
        (move.from_square, move.to_square, board.piece_at(move.from_square))
    ]
    if board.is_castling(move):
        rank = chess.square_rank(move.from_square)
        kingside = board.is_kingside_castling(move)
        rook = chess.square(7 if kingside else 0, rank)
        moving.append(
            (
                rook,
                chess.square(5 if kingside else 3, rank),
                board.piece_at(rook),
            )
        )
    animation = (move, time.monotonic(), moving, origin)
    selected, promotion, drag = None, [], None


def animation_pose(t):
    """Calculate smooth movement and elevation.

    Args:
        t (float): Normalized animation time.

    Returns:
        tuple: Movement progress and elevation.
    """
    t = max(0.0, min(1.0, t))
    progress = max(0.0, min(1.0, (t - 0.2) / 0.6))
    return progress**2 * (3 - 2 * progress), 36 * min(
        1.0, t / 0.2, (1 - t) / 0.2
    )


def select_square(pos, origin=None):
    """Select a piece or process its destination.

    Args:
        pos (tuple): Selected screen coordinates.
        origin (tuple or None): Drag starting position.
    """
    global selected, promotion
    if (
        animation is not None
        or result is not None
        or promotion
        or (mode == "single" and board.turn != human)
    ):
        return
    square = pick_square(pos, origin is not None)
    if square is None:
        return
    piece = board.piece_at(square)
    if piece and piece.color == board.turn:
        selected = square
        return
    moves = [
        m
        for m in board.legal_moves
        if m.from_square == selected and m.to_square == square
    ]
    if len(moves) > 1:
        promotion = moves
    elif moves:
        start_animation(moves[0], origin)
    else:
        selected = None


def draw_piece(piece, cx, cy, lift=0):
    """Render a chess piece in the scene.

    Args:
        piece (chess.Piece): Piece to render.
        cx (float): Horizontal center.
        cy (float): Vertical center.
        lift (float): Piece elevation.
    """
    scene.draw_piece(screen, piece.symbol(), cx, cy, lift)


def drag_position(pos):
    """Locate the actively dragged piece.

    Args:
        pos (tuple): Mouse coordinates.

    Returns:
        tuple: New piece center.
    """
    x, y = center(drag[0])
    start_x, start_y = drag[1]
    return x + pos[0] - start_x, y + pos[1] - start_y


def draw_board():
    """Draw the board, pieces, highlights, and animations."""
    targets = {
        m.to_square for m in board.legal_moves if m.from_square == selected
    }
    scene.board_frame(screen)
    for row in range(8):
        for col in range(8):
            sq = square_at(col, row)
            color = THEMES[options["theme"]][(row + col) % 2]
            edge = (
                RED
                if board.is_check() and sq == board.king(board.turn)
                else GOLD
                if sq == selected
                else BLUE
                if board.move_stack
                and sq in (board.peek().from_square, board.peek().to_square)
                else None
            )
            scene.draw_tile(
                screen,
                col,
                row,
                color,
                edge,
                sq in targets,
                board.piece_at(sq) is not None,
            )
    hidden = {a for a, _, _ in animation[2]} if animation else set()
    if drag and drag[2] and result is None:
        hidden.add(drag[0])
    for row in range(8):
        for col in range(8):
            sq = square_at(col, row)
            piece = board.piece_at(sq)
            if piece and sq not in hidden:
                draw_piece(piece, *center(sq), 7 if sq == selected else 0)
    if drag and drag[2] and board.piece_at(drag[0]):
        draw_piece(
            board.piece_at(drag[0]), *drag_position(pygame.mouse.get_pos()), 20
        )
    if animation:
        move, started, moving, origin = animation
        t = (time.monotonic() - started) / MOVE_SECONDS
        progress, lift = animation_pose(t)
        for i, (start_sq, end_sq, piece) in enumerate(moving):
            x, y = origin if i == 0 and origin else center(start_sq)
            tx, ty = center(end_sq)
            draw_piece(
                piece,
                x + (tx - x) * progress,
                y + (ty - y) * progress,
                lift
                + (20 if origin and i == 0 else 7 if i == 0 else 0)
                * max(0, 1 - t / 0.2),
            )
    for i in range(8):
        text(
            "abcdefgh"[i if human else 7 - i],
            small,
            GRAY,
            scene.center(i, 7)[0],
            610,
        )
        text(
            str(8 - i if human else i + 1),
            small,
            GRAY,
            BX - 24,
            scene.center(0, i)[1],
        )
    text("V  |  3D", small, GRAY, 300, 638)


def time_label(value):
    """Format a clock value.

    Args:
        value (float): Remaining seconds.

    Returns:
        str: Time in MM:SS format.
    """
    seconds = math.ceil(value)
    return f"{seconds // 60:02}:{seconds % 60:02}"


def draw_game(buttons):
    """Render the match interface.

    Args:
        buttons (dict): Receives the game button rectangles.
    """
    text("JARWAN ARENA", normal, BLUE, 300, 30)
    draw_board()
    pygame.draw.rect(screen, PANEL, (580, 30, 400, 600), border_radius=12)
    for side, x in [(True, 680), (False, 880)]:
        name = (
            "Computer"
            if mode == "single" and side != human
            else "White"
            if side
            else "Black"
        )
        text(name, small, GRAY, x, 54)
        text(
            time_label(times[side]),
            title,
            BLUE if board.turn == side and result is None else WHITE,
            x,
            92,
            175,
        )
    status = tr(
        "Computer thinking..."
        if mode == "single" and board.turn != human
        else "Your turn"
        if mode == "single"
        else "White to move"
        if board.turn
        else "Black to move"
    )
    if board.is_check():
        status += " - " + tr("CHECK")
    if result is not None:
        winner, reason = result
        status = tr(
            "Draw!"
            if winner is None
            else ("You win!" if winner == human else "Computer wins!")
            if mode == "single"
            else "White wins!"
            if winner
            else "Black wins!"
        )
        if reason:
            status += " - " + tr(reason)
    text(status, normal, BLUE, 780, 137, 380)
    text(tr("Moves: {}").format(len(history)), small, WHITE, 780, 165)
    for side, y in [(True, 189), (False, 231)]:
        text(
            "Captured by white" if side else "Captured by black",
            small,
            GRAY,
            780,
            y,
        )
        icons = "".join(
            SYMBOL[p.symbol().lower()]
            for p in captures
            if p and p.color != side
        )
        text(icons or "-", mini, WHITE if not side else GRAY, 780, y + 19, 375)
    text("MOVE HISTORY", normal, WHITE, 780, 280)
    for i, move in enumerate(history[-6:]):
        text(
            f"{max(0, len(history) - 6) + i + 1}. {move}",
            small,
            GRAY,
            780,
            305 + i * 20,
        )
    if promotion:
        text("Choose promotion", small, BLUE, 780, 430)
        for i, p in enumerate("QRBN"):
            button(buttons, p, p, 600 + i * 90, 445, 83, 35)
    elif result is None:
        button(buttons, "UNDO", "UNDO", 600, 445, 172, 37)
        if (mode == "two" or board.turn == human) and board.can_claim_draw():
            button(buttons, "claim", "CLAIM DRAW", 780, 445, 180, 37)
    button(buttons, "RESTART", "RESTART", 600, 495, 360, 43)
    button(buttons, "BACK", "MAIN MENU", 600, 548, 360, 43)


def draw_page():
    """Render the current page.

    Returns:
        dict: Button identifiers and rectangles.
    """
    buttons = {}
    screen.fill(BG)
    if page == "game":
        draw_game(buttons)
    elif page == "menu":
        text("♔  ♚", pieces, BLUE, 500, 85)
        text("JARWAN ARENA", title, BLUE, 500, 160)
        text("Think. Plan. Win.", small, GRAY, 500, 211)
        for i, label in enumerate(
            ["SINGLE PLAYER", "TWO PLAYERS", "SETTINGS", "STATISTICS", "EXIT"]
        ):
            button(buttons, label, label, 320, 255 + i * 67)
        text("Version 3.0", small, GRAY, 500, 630)
    elif page == "SINGLE PLAYER":
        text("SELECT DIFFICULTY", title, BLUE, 500, 135)
        for i, level in enumerate(["Easy", "Medium", "Hard"]):
            button(buttons, level, level, 320, 220 + i * 78)
        button(buttons, "BACK", "BACK", 320, 505)
    elif page == "SETTINGS":
        text("SETTINGS", title, BLUE, 500, 65)
        for i, (key, label) in enumerate(
            zip(
                choices,
                [
                    "Language",
                    "Minutes per player",
                    "Player color",
                    "Board theme",
                    "Sound",
                    "Fullscreen",
                ],
            )
        ):
            y = 135 + i * 65
            value = options[key]
            shown = (
                LANGUAGES[value]
                if key == "language"
                else "On"
                if value is True
                else "Off"
                if value is False
                else str(value)
            )
            text(label, normal, GRAY, 300, y + 23, 300)
            button(buttons, key, "<  " + tr(shown) + "  >", 480, y, 360)
        button(buttons, "BACK", "BACK", 320, 555)
    elif page == "STATISTICS":
        text("STATISTICS", title, BLUE, 500, 60)
        for i, (heading, keys) in enumerate(
            [
                ("SINGLE PLAYER", list(stats)[:3]),
                ("TWO PLAYERS", list(stats)[3:]),
            ]
        ):
            y = 135 + i * 210
            text(heading, normal, BLUE, 500, y)
            for j, key in enumerate(keys):
                x = 170 + j * 330
                text(key, small, GRAY, x, y + 53)
                text(str(stats[key]), title, WHITE, x, y + 100)
        total = sum(stats[k] for k in ("Wins", "Losses", "Draws"))
        text(
            tr("Win rate: {}%").format(
                round(100 * stats["Wins"] / total) if total else 0
            ),
            normal,
            BLUE,
            500,
            285,
        )
        button(buttons, "BACK", "BACK", 320, 555)
    message = (
        "Data could not be saved"
        if save_failed
        else "Data could not be loaded"
        if load_failed
        else notice
    )
    if message:
        text(message, small, RED, 500, 650, 950)
    return buttons


def main(argv=None):
    """Run the application with optional custom data and cover paths.

    Args:
        argv (list or None): Command-line arguments, or None to use sys.argv.

    Returns:
        int: Zero after normal exit, one after an unrecoverable error.
    """
    global DATA, COVER, title, normal, small, pieces, mini, sound
    global page, mode, difficulty, job, job_started, animation, drag, last_tick
    parser = argparse.ArgumentParser(description="JARWAN ARENA")
    parser.add_argument(
        "--data",
        type=Path,
        default=DATA,
        help="Path to the settings and statistics file",
    )
    parser.add_argument(
        "--cover",
        type=Path,
        default=COVER,
        help="Path to the optional cover image",
    )
    args = parser.parse_args(argv)
    DATA, COVER = args.data, args.cover
    pool = None
    try:
        load_data()
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        display()
        clock = pygame.time.Clock()
        title, normal, small = (
            interface_font(48, True),
            interface_font(21, True),
            interface_font(16),
        )
        symbol_fonts = ("segoeuisymbol", "dejavusans", "notosanssymbols2")
        pieces = pygame.font.SysFont(symbol_fonts, 49)
        mini = pygame.font.SysFont(symbol_fonts, 22)
        sound = None
        try:
            if pygame.mixer.get_init():
                rate, fmt, channels = pygame.mixer.get_init()
                if fmt == -16:
                    samples = array(
                        "h",
                        (
                            int(
                                (
                                    8500
                                    * math.sin(2 * math.pi * 185 * i / rate)
                                    + 2200
                                    * math.sin(2 * math.pi * 820 * i / rate)
                                )
                                * math.exp(-65 * i / rate)
                            )
                            for i in range(int(rate * 0.12))
                            for _ in range(channels)
                        ),
                    )
                    sound = pygame.mixer.Sound(buffer=samples.tobytes())
        except (pygame.error, OSError) as error:
            LOG.warning("Sound initialization failed: %s", error)
        pool = ThreadPoolExecutor(max_workers=1)
        running = splash()
        while running:
            if result is not None:
                drag = None
            if animation:
                last_tick = time.monotonic()
                if last_tick - animation[1] >= MOVE_SECONDS:
                    move = animation[0]
                    animation = None
                    make_move(move)
            else:
                advance_clock()
            buttons = draw_page()
            pygame.display.flip()
            events = pygame.event.get()
            if any(event.type == pygame.QUIT for event in events):
                break
            for event in events:
                if (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_v
                    and page == "game"
                    and not animation
                    and not drag
                ):
                    scene.toggle_camera()
                if (
                    event.type == pygame.KEYDOWN
                    and event.key == pygame.K_ESCAPE
                ):
                    discard_job()
                    animation = drag = None
                    page = "menu"
                    break
                if (
                    event.type == pygame.MOUSEMOTION
                    and drag
                    and math.dist(event.pos, drag[1]) > 6
                ):
                    drag = (drag[0], drag[1], True)
                if (
                    event.type == pygame.MOUSEBUTTONUP
                    and event.button == 1
                    and drag
                ):
                    was_drag, pos = drag[2], drag_position(event.pos)
                    drag = None
                    if was_drag:
                        select_square(pos, pos)
                if (
                    event.type != pygame.MOUSEBUTTONDOWN
                    or event.button != 1
                    or not running
                ):
                    continue
                drag = None
                previous_page = page
                clicked = next(
                    (
                        key
                        for key, rect in buttons.items()
                        if rect.collidepoint(event.pos)
                    ),
                    None,
                )
                if clicked == "EXIT":
                    running = False
                elif clicked == "BACK":
                    discard_job()
                    animation = drag = None
                    page = "menu"
                elif page == "SETTINGS" and clicked in choices:
                    values = choices[clicked]
                    options[clicked] = values[
                        (values.index(options[clicked]) + 1) % len(values)
                    ]
                    if clicked == "fullscreen":
                        display()
                    pygame.display.set_caption(tr("JARWAN ARENA"))
                    save_data()
                elif page == "menu" and clicked == "TWO PLAYERS":
                    mode = "two"
                    reset_game()
                    page = "game"
                elif page == "menu" and clicked:
                    page = clicked
                elif page == "SINGLE PLAYER" and clicked in (
                    "Easy",
                    "Medium",
                    "Hard",
                ):
                    mode, difficulty = "single", clicked
                    reset_game()
                    page = "game"
                elif page == "game":
                    if clicked == "RESTART":
                        reset_game(False)
                    elif animation is not None:
                        pass
                    elif clicked == "UNDO":
                        drag = None
                        undo_move()
                    elif (
                        clicked == "claim"
                        and result is None
                        and board.can_claim_draw()
                    ):
                        drag = None
                        finish(None)
                    elif promotion and clicked in ("Q", "R", "B", "N"):
                        start_animation(
                            next(
                                m
                                for m in promotion
                                if chess.piece_symbol(m.promotion)
                                == clicked.lower()
                            )
                        )
                    elif clicked is None:
                        select_square(event.pos)
                        if (
                            selected is not None
                            and not promotion
                            and not animation
                            and selected == pick_square(event.pos)
                        ):
                            drag = (selected, event.pos, False)
                if page != previous_page:
                    break
            if (
                running
                and page == "game"
                and result is None
                and animation is None
                and mode == "single"
                and board.turn != human
            ):
                if job is None:
                    job_started = time.monotonic()
                    job = pool.submit(computer_move, board.copy(), difficulty)
                elif (
                    job.done()
                    and time.monotonic() - job_started >= THINK_SECONDS
                ):
                    move = computer_result(job, board)
                    job = None
                    if move is not None:
                        start_animation(move)
            clock.tick(60)
        return 0
    except Exception:
        LOG.exception("The game stopped unexpectedly")
        return 1
    finally:
        discard_job()
        if pool is not None:
            pool.shutdown(wait=False, cancel_futures=True)
        save_data()
        pygame.quit()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.WARNING, format="%(levelname)s: %(message)s"
    )
    raise SystemExit(main())
