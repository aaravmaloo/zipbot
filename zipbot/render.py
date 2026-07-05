"""
render.py
Draws the solved Zip path as a PNG that visually matches the game's board:
dark cells, light grid lines, white numbered circles, thick wall bars, and
the solution path drawn as a colored line connecting cell centers in order.
"""

import logging
from PIL import Image, ImageDraw, ImageFont

log = logging.getLogger("zipbot.render")

BG_COLOR = (26, 28, 33)
GRID_LINE_COLOR = (70, 73, 80)
WALL_COLOR = (235, 235, 235)
CIRCLE_COLOR = (235, 235, 235)
CIRCLE_TEXT_COLOR = (20, 20, 20)
PATH_COLOR = (56, 152, 210)
START_CIRCLE_COLOR = (35, 110, 140)
CELL_SIZE = 90
MARGIN = 30


def render_solution(rows, cols, numbers, walls, path, out_path):
    """
    rows, cols: grid dimensions
    numbers: dict {(r,c): number}
    walls: set of frozenset({(r1,c1),(r2,c2)})
    path: solved list of (r,c) in visit order
    out_path: file path to save the PNG to
    """
    width = cols * CELL_SIZE + 2 * MARGIN
    height = rows * CELL_SIZE + 2 * MARGIN

    img = Image.new("RGB", (width, height), BG_COLOR)
    draw = ImageDraw.Draw(img)

    def cell_xy(r, c):
        x = MARGIN + c * CELL_SIZE + CELL_SIZE // 2
        y = MARGIN + r * CELL_SIZE + CELL_SIZE // 2
        return x, y

    # grid lines
    for r in range(rows + 1):
        y = MARGIN + r * CELL_SIZE
        draw.line([(MARGIN, y), (MARGIN + cols * CELL_SIZE, y)], fill=GRID_LINE_COLOR, width=2)
    for c in range(cols + 1):
        x = MARGIN + c * CELL_SIZE
        draw.line([(x, MARGIN), (x, MARGIN + rows * CELL_SIZE)], fill=GRID_LINE_COLOR, width=2)

    draw.rectangle(
        [MARGIN, MARGIN, MARGIN + cols * CELL_SIZE, MARGIN + rows * CELL_SIZE],
        outline=GRID_LINE_COLOR, width=3
    )

    # solution path -- drawn before the circles so numbers stay legible on top
    if len(path) > 1:
        line_points = [cell_xy(r, c) for (r, c) in path]
        draw.line(line_points, fill=PATH_COLOR, width=18, joint="curve")
        for (x, y) in line_points:
            draw.ellipse([x - 9, y - 9, x + 9, y + 9], fill=PATH_COLOR)

    # walls -- thick bars on the relevant cell boundary
    wall_thickness = 10
    for wall in walls:
        (r1, c1), (r2, c2) = tuple(wall)
        if r1 == r2:
            c_left = min(c1, c2)
            x = MARGIN + (c_left + 1) * CELL_SIZE
            y0 = MARGIN + r1 * CELL_SIZE + 6
            y1 = MARGIN + (r1 + 1) * CELL_SIZE - 6
            draw.rectangle([x - wall_thickness // 2, y0, x + wall_thickness // 2, y1], fill=WALL_COLOR)
        else:
            r_top = min(r1, r2)
            y = MARGIN + (r_top + 1) * CELL_SIZE
            x0 = MARGIN + c1 * CELL_SIZE + 6
            x1 = MARGIN + (c1 + 1) * CELL_SIZE - 6
            draw.rectangle([x0, y - wall_thickness // 2, x1, y + wall_thickness // 2], fill=WALL_COLOR)

    # numbered circles on top of everything
    font = _load_font(34)
    circle_r = 26
    start_cell = min(numbers, key=lambda cell: numbers[cell])
    for (r, c), n in numbers.items():
        x, y = cell_xy(r, c)
        fill = START_CIRCLE_COLOR if (r, c) == start_cell else CIRCLE_COLOR
        draw.ellipse([x - circle_r, y - circle_r, x + circle_r, y + circle_r], fill=fill)
        text = str(n)
        bbox = draw.textbbox((0, 0), text, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        text_color = CIRCLE_TEXT_COLOR if fill == CIRCLE_COLOR else (235, 235, 235)
        draw.text((x - tw / 2 - bbox[0], y - th / 2 - bbox[1]), text, fill=text_color, font=font)

    img.save(out_path)
    log.info(f"Saved solution image to {out_path}")
    return out_path


def _load_font(size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:\\Windows\\Fonts\\arialbd.ttf",
        "C:\\Windows\\Fonts\\seguisb.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    log.warning("Could not load a nice bold font -- falling back to PIL default (may look small).")
    return ImageFont.load_default()
