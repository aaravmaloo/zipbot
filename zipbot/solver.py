"""
solver.py
Generalized Zip puzzle solver: finds a Hamiltonian path over an R x C grid
that visits numbered cells in increasing order, respecting wall constraints
(which may be an empty set -- fully supported).
"""

import logging

log = logging.getLogger("zipbot.solver")


class ZipPuzzle:
    def __init__(self, rows, cols, numbers, walls=None):
        """
        rows, cols: grid dimensions
        numbers: dict {(r,c): number} where number in 1..N
        walls: set of frozenset({(r1,c1),(r2,c2)}) blocked edges (can be empty/None)
        """
        self.rows = rows
        self.cols = cols
        self.numbers = numbers
        self.walls = walls or set()
        self.num_to_cell = {v: k for k, v in numbers.items()}
        self.max_num = max(numbers.values()) if numbers else 0

        if sorted(numbers.values()) != list(range(1, self.max_num + 1)):
            raise ValueError(
                f"Numbered cells must be a clean 1..N sequence, got {sorted(numbers.values())}"
            )

    def is_wall(self, a, b):
        return frozenset((a, b)) in self.walls

    def neighbors(self, cell):
        r, c = cell
        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < self.rows and 0 <= nc < self.cols:
                n = (nr, nc)
                if not self.is_wall(cell, n):
                    yield n

    def solve(self):
        """
        Returns list of (r,c) tuples representing the full path, or None if
        unsolvable. Works correctly with zero walls (pure Hamiltonian path
        constrained only by number order).
        """
        total_cells = self.rows * self.cols
        if not self.numbers:
            log.error("No numbered cells provided -- cannot anchor a solve.")
            return None

        start = self.num_to_cell[1]
        visited = {start}
        path = [start]

        def backtrack(cell, next_target):
            if len(path) == total_cells:
                return next_target > self.max_num

            # Heuristic ordering: prefer neighbors that are the required
            # next number (forces progress), otherwise plain cells.
            candidates = list(self.neighbors(cell))

            def priority(n):
                if n in self.numbers:
                    return 0 if self.numbers[n] == next_target else 2
                return 1

            candidates.sort(key=priority)

            for n in candidates:
                if n in visited:
                    continue
                if n in self.numbers and self.numbers[n] != next_target:
                    continue
                visited.add(n)
                path.append(n)
                nt = next_target + 1 if (n in self.numbers and self.numbers[n] == next_target) else next_target
                if backtrack(n, nt):
                    return True
                path.pop()
                visited.remove(n)
            return False

        nt = 2 if self.numbers[start] == 1 else 1
        log.info(f"Solving {self.rows}x{self.cols} grid, {len(self.numbers)} numbers, {len(self.walls)} walls...")
        if backtrack(start, nt):
            log.info(f"Solved! Path covers all {total_cells} cells.")
            return path
        log.error("No solution found. Check detected numbers/walls for errors.")
        return None
