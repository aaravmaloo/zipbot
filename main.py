#!/usr/bin/env python3
"""
main.py -- ZipBot: solves a LinkedIn Zip puzzle from a screenshot and
outputs a PNG showing the solved path. No mouse automation, no display
coordinates to get wrong -- just image in, image out.

Usage:
    python main.py path/to/screenshot.png
    python main.py --clipboard              # read image from clipboard instead of a file

Output: solution.png saved next to this script (or --out to choose a path).
Logs every detection/solve step to console and to zipbot.log.
"""

import argparse
import logging
import sys
from pathlib import Path

from zipbot import detector, ocr, solver, render, clipboard

log = logging.getLogger("zipbot")


def setup_logging(verbose):
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"

    root = logging.getLogger()
    root.setLevel(level)

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(logging.Formatter(fmt, datefmt="%H:%M:%S"))
    root.addHandler(console)

    filehandler = logging.FileHandler("zipbot.log", mode="w")
    filehandler.setFormatter(logging.Formatter(fmt))
    root.addHandler(filehandler)


def print_solution_grid(path, rows, cols):
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for i, (r, c) in enumerate(path):
        grid[r][c] = str(i)
    log.info("Solution (visit order per cell):")
    for row in grid:
        log.info("  " + " ".join(f"{v:>3}" for v in row))


def main():
    parser = argparse.ArgumentParser(description="ZipBot -- solve a LinkedIn Zip puzzle, output a solved PNG")
    parser.add_argument("image", type=str, nargs="?", default=None,
                         help="Path to the puzzle screenshot. Omit if using --clipboard.")
    parser.add_argument("--clipboard", action="store_true",
                         help="Read the puzzle screenshot from the clipboard instead of a file.")
    parser.add_argument("--out", type=str, default="solution.png",
                         help="Where to save the solved PNG (default: solution.png next to this script).")
    parser.add_argument("-v", "--verbose", action="store_true", help="Debug-level logging.")
    args = parser.parse_args()

    setup_logging(args.verbose)

    log.info("=" * 60)
    log.info("ZipBot starting")
    log.info("=" * 60)

    if args.clipboard:
        log.info("Reading screenshot from clipboard...")
        pil_img = clipboard.get_clipboard_image()
        img, arr = detector.load_image(pil_img)
    elif args.image:
        log.info(f"Loading screenshot from file: {args.image}")
        img, arr = detector.load_image(args.image)
    else:
        parser.error("Provide a screenshot path or use --clipboard.")
        return

    log.info(f"Image size: {img.size}")

    # Step 1: detect grid
    log.info("Detecting grid lines...")
    row_bounds, col_bounds = detector.detect_grid(arr)
    rows, cols = len(row_bounds) - 1, len(col_bounds) - 1
    log.info(f"Grid detected: {rows} rows x {cols} cols")

    # Step 2: detect numbered cells
    log.info("Detecting numbered cells...")
    has_number_mask = detector.detect_numbers_mask(arr, row_bounds, col_bounds)
    candidate_cells = [cell for cell, has_num in has_number_mask.items() if has_num]
    log.info(f"Found {len(candidate_cells)} candidate numbered cells: {sorted(candidate_cells)}")

    # Step 3: OCR the digits
    log.info("Reading digits via OCR...")
    numbers = ocr.read_all_numbers(arr, row_bounds, col_bounds, candidate_cells)
    if len(numbers) != len(candidate_cells):
        log.warning("Some numbered cells failed OCR -- solve may fail or be wrong.")
    log.info(f"Numbers map: {numbers}")

    # Step 4: detect walls (may legitimately be empty)
    log.info("Detecting walls...")
    walls = detector.detect_walls(arr, row_bounds, col_bounds)
    if not walls:
        log.info("No walls detected -- solving as an open grid.")
    else:
        log.info(f"Walls detected: {sorted(tuple(sorted(w)) for w in walls)}")

    # Step 5: solve
    log.info("Running solver...")
    puzzle = solver.ZipPuzzle(rows, cols, numbers, walls)
    path = puzzle.solve()

    if path is None:
        log.error("FAILED to find a solution. Possible causes:")
        log.error("  - OCR misread a digit (check the numbers map above)")
        log.error("  - Wall detection missed or hallucinated a wall")
        log.error("  - Screenshot crop cuts off part of the grid")
        log.error("Try --verbose for detailed detection logs.")
        sys.exit(1)

    print_solution_grid(path, rows, cols)
    log.info(f"Full path ({len(path)} cells): {path}")

    # Step 6: render the solution PNG
    out_path = render.render_solution(rows, cols, numbers, walls, path, args.out)
    log.info(f"Done. Solution image: {Path(out_path).resolve()}")


if __name__ == "__main__":
    main()
