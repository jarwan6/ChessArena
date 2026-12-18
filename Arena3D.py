"""Procedural 3D chess models, orthographic camera, and software renderer.

Attributes:
    SIZE (int): Board square width in world-to-screen pixels.
    LEFT (int): Left edge of the board.
    BOTTOM (int): Bottom edge of the board.
    ANGLE (int): Current camera elevation angle in degrees.
    GOLD (tuple): Decorative gold material color.
    IVORY (tuple): White piece material color.
    EBONY (tuple): Black piece material color.
"""

import math
from functools import lru_cache

SIZE, LEFT, BOTTOM = 64, 44, 574
ANGLE = 53
GOLD = (190, 132, 52)
IVORY = (221, 208, 178)
EBONY = (68, 74, 81)


def camera():
    """Return the sine and cosine of the camera angle.

    Returns:
        tuple: Sine and cosine of the current angle.
    """
    a = math.radians(ANGLE)
    return math.sin(a), math.cos(a)


def toggle_camera():
    """Switch between the two camera angles."""
    global ANGLE
    ANGLE = 65 if ANGLE == 53 else 53


def project(x, y, z=0):
    """Project a world-space point onto the screen.

    Args:
        x (float): Horizontal world coordinate.
        y (float): Depth coordinate.
        z (float): Height above the board.

    Returns:
        tuple: Projected screen coordinates.
    """
    s, c = camera()
    return LEFT + SIZE * x, BOTTOM + SIZE * ((y - 8) * s - z * c)


def ground(pos):
    """Convert screen coordinates to board coordinates.

    Args:
        pos (tuple): Screen coordinates.

    Returns:
        tuple: Column and row on the board surface.
    """
    s, _ = camera()
    return (pos[0] - LEFT) / SIZE, 8 + (pos[1] - BOTTOM) / (SIZE * s)


def center(col, row):
    """Project the center of a board square.

    Args:
        col (int): Board column.
        row (int): Board row.

    Returns:
        tuple: Screen coordinates of the square center.
    """
    return project(col + 0.5, row + 0.5)


def rect(col, row, w=1, h=1):
    """Calculate projected corners of a board rectangle.

    Args:
        col (float): Left board coordinate.
        row (float): Front row coordinate.
        w (float): Width in board units.
        h (float): Height in board units.

    Returns:
        list: Four projected corner points.
    """
    return [
        project(col, row),
        project(col + w, row),
        project(col + w, row + h),
        project(col, row + h),
    ]


def lathe(faces, profile, color, n=48):
    """Build a rotational surface from a height-radius profile.

    Args:
        faces (list): Receives the generated colored faces.
        profile (list): Height and radius pairs.
        color (tuple): RGB face color.
        n (int): Number of subdivisions per ring.
    """
    rings = [
        [
            (
                r * math.cos(2 * math.pi * i / n),
                r * math.sin(2 * math.pi * i / n),
                z,
            )
            for i in range(n)
        ]
        for z, r in profile
    ]
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append(((a[i], a[j], b[j], b[i]), color))
    if rings:
        faces.extend(
            ((tuple(reversed(rings[0])), color), (tuple(rings[-1]), color))
        )


def box(faces, x, y, z, w, d, h, color):
    """Append a rectangular solid to a mesh.

    Args:
        faces (list): Receives the generated colored faces.
        x (float): Horizontal center.
        y (float): Depth center.
        z (float): Base height.
        w (float): Width.
        d (float): Depth.
        h (float): Height.
        color (tuple): RGB face color.
    """
    a, b = x - w / 2, x + w / 2
    c, e = y - d / 2, y + d / 2
    v = [
        (a, c, z),
        (b, c, z),
        (b, e, z),
        (a, e, z),
        (a, c, z + h),
        (b, c, z + h),
        (b, e, z + h),
        (a, e, z + h),
    ]
    for ids in (
        (3, 2, 1, 0),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
        (4, 5, 6, 7),
    ):
        faces.append((tuple(v[i] for i in ids), color))


def sphere(faces, x, y, z, r, color):
    """Append a spherical mesh.

    Args:
        faces (list): Receives the generated colored faces.
        x (float): Horizontal center.
        y (float): Depth center.
        z (float): Height of the center.
        r (float): Sphere radius.
        color (tuple): RGB face color.
    """
    sub = []
    lathe(
        sub,
        [
            (
                z - r * math.cos(i * math.pi / 12),
                r * math.sin(i * math.pi / 12),
            )
            for i in range(13)
        ],
        color,
        32,
    )
    faces.extend(
        (tuple((a + x, b + y, c) for a, b, c in vs), col) for vs, col in sub
    )


def horse(faces, color):
    """Append the knight head geometry.

    Args:
        faces (list): Receives the generated colored faces.
        color (tuple): RGB face color.
    """
    outline = [
        (-0.25, 0.32),
        (0.25, 0.32),
        (0.26, 0.64),
        (0.18, 0.91),
        (0.06, 1.15),
        (-0.03, 1.28),
        (-0.08, 1.12),
        (-0.16, 1.24),
        (-0.20, 1.04),
        (-0.37, 0.91),
        (-0.36, 0.74),
        (-0.23, 0.70),
        (-0.12, 0.82),
        (-0.04, 0.72),
        (-0.18, 0.55),
    ]
    cx = sum(x for x, z in outline) / len(outline)
    cz = sum(z for x, z in outline) / len(outline)
    rings = [
        [(cx + (x - cx) * scale, y, cz + (z - cz) * scale) for x, z in outline]
        for y, scale in [(-0.17, 0.82), (-0.12, 1), (0.12, 1), (0.17, 0.82)]
    ]
    for a, b in zip(rings, rings[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a)
            faces.append(((b[i], b[j], a[j], a[i]), color))
    faces += [(tuple(rings[0]), color), (tuple(reversed(rings[-1])), color)]
    sphere(faces, -0.17, 0.174, 0.96, 0.035, GOLD)
    sphere(faces, -0.17, -0.174, 0.96, 0.035, GOLD)


@lru_cache(maxsize=12)
def model(symbol):
    """Build and cache a chess piece mesh.

    Args:
        symbol (str): Piece symbol; uppercase means white.

    Returns:
        tuple: Mesh faces paired with their colors.

    Raises:
        ValueError: If the symbol is not a chess piece.
    """
    if len(symbol) != 1 or symbol.lower() not in "pnbrqk":
        raise ValueError("Unknown chess piece symbol")
    color = IVORY if symbol.isupper() else EBONY
    k = symbol.lower()
    f = []
    lathe(
        f,
        [(0, 0.33), (0.025, 0.36), (0.08, 0.36), (0.115, 0.32), (0.15, 0.31)],
        color,
    )
    lathe(f, [(0.075, 0.361), (0.092, 0.36), (0.105, 0.337)], GOLD)
    lathe(
        f,
        [(0.15, 0.31), (0.20, 0.29), (0.23, 0.32), (0.27, 0.29), (0.32, 0.23)],
        color,
    )
    if k == "p":
        lathe(
            f,
            [
                (0.31, 0.23),
                (0.38, 0.17),
                (0.49, 0.12),
                (0.59, 0.14),
                (0.62, 0.20),
                (0.66, 0.20),
                (0.69, 0.13),
            ],
            color,
        )
        sphere(f, 0, 0, 0.81, 0.19, color)
    elif k == "n":
        horse(f, color)
    elif k == "r":
        lathe(
            f,
            [
                (0.31, 0.23),
                (0.37, 0.22),
                (0.44, 0.19),
                (0.76, 0.19),
                (0.82, 0.26),
                (0.88, 0.29),
                (0.99, 0.29),
            ],
            color,
        )
        lathe(f, [(0.84, 0.282), (0.87, 0.295), (0.90, 0.29)], GOLD)
        for i in range(6):
            a = i * math.tau / 6
            box(
                f,
                0.205 * math.cos(a),
                0.205 * math.sin(a),
                0.98,
                0.14,
                0.14,
                0.15,
                color,
            )
    else:
        height = {"b": 0.99, "q": 1.16, "k": 1.22}[k]
        lathe(
            f,
            [
                (0.31, 0.23),
                (0.39, 0.17),
                (0.58, 0.13),
                (0.77, 0.15),
                (height - 0.16, 0.19),
                (height - 0.12, 0.23),
                (height - 0.08, 0.24),
                (height - 0.03, 0.19),
                (height, 0.16),
            ],
            color,
        )
        lathe(
            f,
            [
                (height - 0.12, 0.231),
                (height - 0.10, 0.246),
                (height - 0.085, 0.242),
            ],
            GOLD,
        )
        if k == "b":
            lathe(
                f,
                [
                    (height, 0.14),
                    (height + 0.06, 0.20),
                    (height + 0.13, 0.19),
                    (height + 0.24, 0.10),
                    (height + 0.31, 0.035),
                    (height + 0.34, 0),
                ],
                color,
            )
            sphere(f, 0, 0, height + 0.34, 0.055, GOLD)
        elif k == "q":
            lathe(
                f,
                [
                    (height, 0.17),
                    (height + 0.06, 0.22),
                    (height + 0.13, 0.29),
                    (height + 0.17, 0.29),
                ],
                color,
            )
            for i in range(8):
                a = i * math.tau / 8
                x, y = 0.245 * math.cos(a), 0.245 * math.sin(a)
                sphere(f, x, y, height + 0.18, 0.075, GOLD)
            sphere(f, 0, 0, height + 0.18, 0.13, color)
        else:
            lathe(
                f,
                [
                    (height, 0.16),
                    (height + 0.06, 0.23),
                    (height + 0.13, 0.21),
                    (height + 0.17, 0.09),
                ],
                color,
            )
            box(f, 0, 0, height + 0.15, 0.085, 0.085, 0.26, GOLD)
            box(f, 0, 0, height + 0.25, 0.26, 0.085, 0.085, GOLD)
    return tuple(f)


def normal(v):
    """Calculate a normalized face normal.

    Args:
        v (tuple): At least three vertices of a face.

    Returns:
        tuple: Normal vector components.
    """
    a, b, c = v[:3]
    u = [b[i] - a[i] for i in range(3)]
    w = [c[i] - a[i] for i in range(3)]
    n = (
        u[1] * w[2] - u[2] * w[1],
        u[2] * w[0] - u[0] * w[2],
        u[0] * w[1] - u[1] * w[0],
    )
    d = math.sqrt(sum(i * i for i in n)) or 1
    return tuple(i / d for i in n)


@lru_cache(maxsize=24)
def polygons(symbol, angle):
    """Project, shade, and sort model faces by depth.

    Args:
        symbol (str): Chess piece symbol.
        angle (int): Camera angle in degrees.

    Returns:
        tuple: Sorted depth, projected points, and RGB color.
    """
    s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
    out = []
    for v, color in model(symbol):
        nx, ny, nz = normal(v)
        light = max(0, -0.45 * nx + 0.32 * ny + 0.83 * nz)
        shine = max(0, -0.24 * nx + 0.42 * ny + 0.875 * nz) ** 18
        rgb = tuple(
            min(255, round(k * (0.43 + 0.70 * light) + 65 * shine + 7))
            for k in color
        )
        pts = [(x * SIZE, (y * s - z * c) * SIZE) for x, y, z in v]
        depth = sum(y * c + z * s for x, y, z in v) / len(v)
        out.append((depth, pts, rgb))
    return tuple(sorted(out, key=lambda a: a[0]))


@lru_cache(maxsize=24)
def sprite(symbol, angle):
    """Render a cached piece image at the requested camera angle.

    Args:
        symbol (str): Chess piece symbol.
        angle (int): Camera angle in degrees.

    Returns:
        pygame.Surface: Antialiased piece image.
    """
    import pygame

    ss = 3
    surface = pygame.Surface((80 * ss, 132 * ss), pygame.SRCALPHA)
    for _, pts, color in polygons(symbol, angle):
        pygame.draw.polygon(
            surface,
            color,
            [(round((40 + x) * ss), round((104 + y) * ss)) for x, y in pts],
        )
    return pygame.transform.smoothscale(surface, (80, 132))


@lru_cache(maxsize=1)
def piece_shadow():
    """Create and cache the piece shadow.

    Returns:
        pygame.Surface: Transparent shadow image.
    """
    import pygame

    shadow = pygame.Surface((54, 26), pygame.SRCALPHA)
    for i in range(7):
        pygame.draw.ellipse(
            shadow, (0, 0, 0, 12 + i * 7), (i * 2, i, 54 - i * 4, 26 - i * 2)
        )
    return shadow


def draw_piece(screen, symbol, x, y, lift=0):
    """Draw a piece and its shadow.

    Args:
        screen (pygame.Surface): Destination surface.
        symbol (str): Chess piece symbol.
        x (float): Screen center x coordinate.
        y (float): Screen center y coordinate.
        lift (float): Piece elevation.
    """
    shadow = piece_shadow()
    screen.blit(shadow, (round(x - 24), round(y - 9)))

    z = lift / 34
    _, c = camera()
    screen.blit(
        sprite(symbol, ANGLE), (round(x - 40), round(y - 104 - z * SIZE * c))
    )


def hit_piece(symbol, px, py, x, y, lift=0):
    """Check whether a point hits the visible piece.

    Args:
        symbol (str): Chess piece symbol.
        px (float): Mouse x coordinate.
        py (float): Mouse y coordinate.
        x (float): Piece center x coordinate.
        y (float): Piece center y coordinate.
        lift (float): Piece elevation.

    Returns:
        bool: True if the pixel is inside the visible piece.
    """
    _, c = camera()
    image = sprite(symbol, ANGLE)
    ix, iy = (
        round(px) - round(x - 40),
        round(py) - round(y - 104 - lift / 34 * SIZE * c),
    )
    return 0 <= ix < 80 and 0 <= iy < 132 and image.get_at((ix, iy)).a > 100


def board_frame(screen):
    """Draw the wooden board frame and its sides.

    Args:
        screen (pygame.Surface): Destination surface.
    """
    import pygame

    def poly(pts, color):
        """Draw a colored polygon on the board frame.

        Args:
            pts (list): Polygon vertices.
            color (tuple): RGB fill color.
        """
        pygame.draw.polygon(screen, color, pts)

    a, b, c, d = rect(-0.19, -0.19, 8.38, 8.38)
    depth = 15
    poly([d, c, (c[0], c[1] + depth), (d[0], d[1] + depth)], (75, 42, 24))
    poly([a, d, (d[0], d[1] + depth), (a[0], a[1] + depth)], (50, 27, 17))
    poly([a, b, c, d], (140, 90, 44))
    pygame.draw.lines(
        screen, (236, 192, 103), True, rect(-0.12, -0.12, 8.24, 8.24), 3
    )
    pygame.draw.lines(
        screen, (53, 29, 17), True, rect(-0.035, -0.035, 8.07, 8.07), 2
    )


def draw_tile(
    screen, col, row, color, outline=None, target=False, occupied=False
):
    """Draw a square and optional move or selection highlight.

    Args:
        screen (pygame.Surface): Destination surface.
        col (int): Board column.
        row (int): Board row.
        color (tuple): RGB square color.
        outline (tuple or None): Optional outline color.
        target (bool): Show a legal-move indicator.
        occupied (bool): Whether the target contains a piece.
    """
    import pygame

    pts = rect(col, row)
    pygame.draw.polygon(screen, color, pts)
    shade = tuple(min(255, k + 12) for k in color)
    dark = tuple(max(0, k - 15) for k in color)
    pygame.draw.line(screen, shade, pts[0], pts[1])
    pygame.draw.line(screen, dark, pts[3], pts[2])
    if outline:
        pygame.draw.lines(screen, outline, True, pts, 3)
    if target:
        x, y = center(col, row)
        s, _ = camera()
        r = 25 if occupied else 6
        pygame.draw.ellipse(
            screen,
            (70, 190, 130),
            (round(x - r), round(y - r * s), 2 * r, round(2 * r * s)),
            3 if occupied else 0,
        )
