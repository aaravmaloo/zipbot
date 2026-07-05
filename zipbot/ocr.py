"""
ocr.py
Reads the digit inside each detected numbered circle using pytesseract.
Falls back gracefully with clear errors if tesseract isn't installed.
"""

import logging
import numpy as np
from PIL import Image

log = logging.getLogger("zipbot.ocr")

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


def read_number(arr, row_bounds, col_bounds, r, c):
    """
    Crops the cell at (r,c), isolates the circle, and OCRs the digit(s).
    Returns int or None if no confident read.
    """
    if not TESSERACT_AVAILABLE:
        raise RuntimeError(
            "pytesseract not installed. Run: pip install pytesseract "
            "and install the Tesseract binary (see README)."
        )

    y0, y1 = row_bounds[r], row_bounds[r + 1]
    x0, x1 = col_bounds[c], col_bounds[c + 1]
    cell_h, cell_w = y1 - y0, x1 - x0

    # Trim inward to remove the circle's curved edge (misread as digit
    # strokes, e.g. "3" -> "6"), but not so much that wide double-digit
    # numbers like "11" get clipped. Collect candidate reads across several
    # trim ratios and psm modes. Zip puzzle numbers are always 1-2 digits,
    # so any read longer than 2 digits is OCR noise and gets discarded
    # outright rather than trusted.
    candidates = []
    for trim_ratio in (0.28, 0.22, 0.15):
        trim_y = int(cell_h * trim_ratio)
        trim_x = int(cell_w * trim_ratio)
        crop = arr[y0 + trim_y:y1 - trim_y, x0 + trim_x:x1 - trim_x]

        if crop.size == 0:
            continue

        img = Image.fromarray(crop)
        scale = 4
        img = img.resize((img.width * scale, img.height * scale), Image.LANCZOS)

        gray = np.array(img.convert("L"))
        inverted = 255 - gray
        ocr_img = Image.fromarray(inverted)

        for psm in (8, 13, 7, 6, 10):
            text = pytesseract.image_to_string(
                ocr_img,
                config=f"--psm {psm} -c tessedit_char_whitelist=0123456789"
            ).strip()
            digits = "".join(ch for ch in text if ch.isdigit())
            if digits and len(digits) <= 2:
                candidates.append(digits)

    if not candidates:
        return None

    # Majority vote among the most common length -- most trim/psm combos
    # should agree on a correct 1 or 2 digit reading; truncations (11->1)
    # or noise are rarer and get outvoted.
    from collections import Counter
    counts = Counter(candidates)
    most_common_value, _ = counts.most_common(1)[0]
    return int(most_common_value)


def read_all_numbers(arr, row_bounds, col_bounds, candidate_cells):
    """
    candidate_cells: iterable of (r,c) cells known to contain a circle
    (from detector.detect_numbers_mask).
    Returns dict {(r,c): number}. Logs any cell that failed to read.
    """
    numbers = {}
    for (r, c) in candidate_cells:
        n = read_number(arr, row_bounds, col_bounds, r, c)
        if n is None:
            log.warning(f"Could not OCR number at cell ({r},{c}) -- skipping")
            continue
        numbers[(r, c)] = n
        log.info(f"Cell ({r},{c}) -> number {n}")

    # sanity check: numbers should be 1..N with no duplicates
    values = sorted(numbers.values())
    expected = list(range(1, len(values) + 1))
    if values != expected:
        log.warning(
            f"OCR'd numbers {values} are not a clean 1..{len(values)} "
            f"sequence -- some reads may be wrong. Review before trusting the solve."
        )

    return numbers
