"""
detector.py
Auto-detects the Zip puzzle grid from a screenshot: outer bounds, number of
rows/columns, cell centers, wall positions, and numbered-cell values.

No hardcoded coordinates -- works on any crop/resolution as long as the
puzzle grid (light-gray lines on dark background, white rounded numbered
circles, thick white wall bars) is visible.
"""

import numpy as np
from PIL import Image
import logging

log = logging.getLogger("zipbot.detector")


def load_image(path_or_image):
    if isinstance(path_or_image, Image.Image):
        img = path_or_image.convert("RGB")
    else:
        img = Image.open(path_or_image).convert("RGB")
    return img, np.array(img)


def find_board_bbox(arr):
    """
    NOTE: automatic board-isolation from a full-screen/unpredictable-content
    screenshot was attempted (two different heuristics) and neither proved
    reliable enough to trust blindly on real screenshots. Rather than ship
    a heuristic that silently mis-crops sometimes, this is disabled -- use
    the region-marking flow in clipboard.prompt_for_region() instead, which
    is precise because it's driven by you pointing at the actual corners.

    Always returns None (no isolation applied; caller uses full image).
    """
    return None


def find_grid_lines(arr, axis):
    """
    Find the coordinates of grid lines along one axis.
    axis=0 -> find horizontal lines (returns list of y coords)
    axis=1 -> find vertical lines (returns list of x coords)

    Strategy: grid lines are a consistent light-gray color running the full
    span of the board. We look at the brightness profile summed across the
    other axis, ignoring the bright numbered circles/walls by taking the
    median row/col brightness rather than max (circles are localized blobs,
    lines are full-span).

    After finding raw candidates, we filter to keep only a run of evenly
    spaced lines -- this rejects unrelated UI chrome (buttons, borders)
    below/beside the actual puzzle grid that happens to be bright too.
    """
    gray = arr.mean(axis=2)
    if axis == 0:
        profile = np.median(gray, axis=1)
    else:
        profile = np.median(gray, axis=0)

    threshold = profile.mean() + profile.std() * 1.5
    candidates = np.where(profile > threshold)[0]

    if len(candidates) == 0:
        raise ValueError("No grid lines detected -- is this a Zip puzzle screenshot?")

    # cluster consecutive candidate indices into single line positions
    raw_lines = []
    cluster = [candidates[0]]
    for c in candidates[1:]:
        if c - cluster[-1] <= 2:
            cluster.append(c)
        else:
            raw_lines.append(int(np.mean(cluster)))
            cluster = [c]
    raw_lines.append(int(np.mean(cluster)))

    if len(raw_lines) <= 2:
        return raw_lines

    # find the modal spacing between consecutive lines
    gaps = [raw_lines[i + 1] - raw_lines[i] for i in range(len(raw_lines) - 1)]
    # round gaps to nearest 1px bucket and find the most common value
    from collections import Counter
    gap_counts = Counter(gaps)
    modal_gap = gap_counts.most_common(1)[0][0]
    tolerance = max(3, int(modal_gap * 0.15))

    # keep the longest run of lines whose consecutive gap matches modal_gap
    best_run = [raw_lines[0]]
    current_run = [raw_lines[0]]
    for i in range(1, len(raw_lines)):
        gap = raw_lines[i] - raw_lines[i - 1]
        if abs(gap - modal_gap) <= tolerance:
            current_run.append(raw_lines[i])
        else:
            if len(current_run) > len(best_run):
                best_run = current_run
            current_run = [raw_lines[i]]
    if len(current_run) > len(best_run):
        best_run = current_run

    return best_run


def detect_grid(arr):
    """
    Returns (row_bounds, col_bounds) -- lists of pixel coordinates (in the
    ORIGINAL full image's coordinate space) for the N+1 grid lines defining
    N rows / N cols. Also validates that the grid is roughly square-celled.

    If the input is a large screenshot (e.g. a full-screen live capture),
    first isolates the board's rough bounding box so grid-line detection
    isn't swamped by unrelated UI/page content outside the board.
    """
    bbox = find_board_bbox(arr)
    if bbox is not None:
        top, left, bottom, right = bbox
        sub_arr = arr[top:bottom + 1, left:right + 1]
    else:
        top, left = 0, 0
        sub_arr = arr

    row_lines = find_grid_lines(sub_arr, axis=0)
    col_lines = find_grid_lines(sub_arr, axis=1)

    if len(row_lines) < 2 or len(col_lines) < 2:
        raise ValueError(
            "Could not detect a full grid. This usually means the screenshot "
            "includes too much surrounding UI (browser chrome, page nav, etc). "
            "Crop or screenshot just the puzzle board itself -- e.g. drag-select "
            "only the grid area with Win+Shift+S / Cmd+Shift+Ctrl+4."
        )

    # sanity check: cells should be roughly square (Zip is always a square-cell grid)
    row_gaps = [row_lines[i+1]-row_lines[i] for i in range(len(row_lines)-1)]
    col_gaps = [col_lines[i+1]-col_lines[i] for i in range(len(col_lines)-1)]
    avg_row_gap = sum(row_gaps)/len(row_gaps)
    avg_col_gap = sum(col_gaps)/len(col_gaps)
    if avg_row_gap == 0 or avg_col_gap == 0 or abs(avg_row_gap - avg_col_gap) / max(avg_row_gap, avg_col_gap) > 0.25:
        raise ValueError(
            f"Detected cells aren't square (row size ~{avg_row_gap:.0f}px vs "
            f"col size ~{avg_col_gap:.0f}px) -- grid detection likely picked up "
            f"the wrong lines. Try a tighter crop of just the puzzle board."
        )

    # translate back to full-image coordinate space
    row_lines = [y + top for y in row_lines]
    col_lines = [x + left for x in col_lines]

    log.info(f"Detected {len(row_lines)-1} rows, {len(col_lines)-1} cols")
    log.debug(f"row_lines={row_lines}")
    log.debug(f"col_lines={col_lines}")

    return row_lines, col_lines


def cell_center(row_bounds, col_bounds, r, c):
    y = (row_bounds[r] + row_bounds[r + 1]) // 2
    x = (col_bounds[c] + col_bounds[c + 1]) // 2
    return x, y


def detect_numbers_mask(arr, row_bounds, col_bounds):
    """
    Returns a set of (r, c) cells that contain a numbered white circle,
    based on local brightness (circle interiors are bright white vs dark bg).
    Does NOT determine which number -- that's OCR's job (ocr.py).
    """
    rows = len(row_bounds) - 1
    cols = len(col_bounds) - 1
    has_number = {}
    for r in range(rows):
        for c in range(cols):
            x, y = cell_center(row_bounds, col_bounds, r, c)
            cell_h = row_bounds[r + 1] - row_bounds[r]
            cell_w = col_bounds[c + 1] - col_bounds[c]
            half = int(min(cell_h, cell_w) * 0.3)
            patch = arr[y - half:y + half, x - half:x + half, :]
            if patch.size == 0:
                continue
            brightness = patch.mean()
            has_number[(r, c)] = brightness > 140
    return has_number


def detect_walls(arr, row_bounds, col_bounds):
    """
    Detects thick wall bars on cell boundaries (both horizontal and
    vertical), using the same brightness-threshold approach validated
    manually: wall bars are bright (~230+) and noticeably wider/brighter
    than the thin grid line at that same boundary.

    Returns set of frozenset({(r1,c1),(r2,c2)}) blocked edges.
    """
    rows = len(row_bounds) - 1
    cols = len(col_bounds) - 1
    walls = set()

    # horizontal walls: boundary between row r and r+1, sampled at each col's center x
    for r in range(rows - 1):
        y = row_bounds[r + 1]
        for c in range(cols):
            x, _ = cell_center(row_bounds, col_bounds, r, c)
            patch = arr[max(0, y - 3):y + 4, max(0, x - 4):x + 5, :]
            if patch.size == 0:
                continue
            if patch.mean() > 200:
                walls.add(frozenset({(r, c), (r + 1, c)}))
                log.debug(f"wall: ({r},{c})-({r+1},{c}) brightness={patch.mean():.1f}")

    # vertical walls: boundary between col c and c+1, sampled at each row's center y
    for c in range(cols - 1):
        x = col_bounds[c + 1]
        for r in range(rows):
            _, y = cell_center(row_bounds, col_bounds, r, c)
            patch = arr[max(0, y - 4):y + 5, max(0, x - 3):x + 4, :]
            if patch.size == 0:
                continue
            if patch.mean() > 200:
                walls.add(frozenset({(r, c), (r, c + 1)}))
                log.debug(f"wall: ({r},{c})-({r},{c+1}) brightness={patch.mean():.1f}")

    log.info(f"Detected {len(walls)} wall segments")
    return walls
