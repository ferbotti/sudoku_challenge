from __future__ import annotations

from typing import List, Optional

from vibe_sudoku.core.types import Telemetry

_COLUMN_COUNT = 324
_ROW_DEFS: List[tuple[int, int, int, int]] = []
_ROW_TO_CELL: List[int] = []
_ROW_TO_DIGIT: List[int] = []


for r in range(9):
    for c in range(9):
        cell = r * 9 + c
        box = (r // 3) * 3 + (c // 3)
        for d in range(9):
            col_cell = cell + 1
            col_row = 81 + r * 9 + d + 1
            col_col = 162 + c * 9 + d + 1
            col_box = 243 + box * 9 + d + 1
            _ROW_DEFS.append((col_cell, col_row, col_col, col_box))
            _ROW_TO_CELL.append(cell)
            _ROW_TO_DIGIT.append(d + 1)


class ExactCoverSolver:
    """DLX-based exact cover solver specialised for Sudoku."""

    __slots__ = (
        "left",
        "right",
        "up",
        "down",
        "column",
        "row_id",
        "size",
        "row_head",
        "col_active",
        "solution_stack",
        "solutions",
        "limit",
        "collect_solution",
        "first_solution_rows",
        "fixed_rows",
    )

    def __init__(self) -> None:
        column_count = _COLUMN_COUNT
        header_count = column_count + 1

        self.left = [0] * header_count
        self.right = [0] * header_count
        self.up = list(range(header_count))
        self.down = list(range(header_count))
        self.column = list(range(header_count))
        self.row_id = [-1] * header_count
        self.size = [0] * header_count
        self.row_head = [0] * len(_ROW_DEFS)
        self.col_active = [True] * header_count

        for i in range(header_count):
            self.left[i] = i - 1 if i > 0 else column_count
            self.right[i] = i + 1 if i < column_count else 0

        # Create data nodes for each row definition
        for row_idx, cols in enumerate(_ROW_DEFS):
            row_nodes: List[int] = []
            for col in cols:
                node = len(self.column)
                self.column.append(col)
                self.row_id.append(row_idx)
                self.left.append(0)
                self.right.append(0)

                top = self.up[col]
                self.up.append(top)
                self.down.append(col)
                self.down[top] = node
                self.up[col] = node

                self.size[col] += 1
                row_nodes.append(node)

            count = len(row_nodes)
            for idx, node in enumerate(row_nodes):
                self.left[node] = row_nodes[idx - 1]
                self.right[node] = row_nodes[(idx + 1) % count]

            self.row_head[row_idx] = row_nodes[0]

        self.solution_stack: List[int] = []
        self.solutions = 0
        self.limit = 0
        self.collect_solution = False
        self.first_solution_rows: Optional[List[int]] = None
        self.fixed_rows: List[int] = []

    def cover(self, col: int) -> None:
        left = self.left
        right = self.right
        up = self.up
        down = self.down
        column = self.column
        size = self.size

        self.col_active[col] = False
        right[left[col]] = right[col]
        left[right[col]] = left[col]

        i = down[col]
        while i != col:
            j = self.right[i]
            while j != i:
                up[down[j]] = up[j]
                down[up[j]] = down[j]
                size[column[j]] -= 1
                j = self.right[j]
            i = down[i]

    def uncover(self, col: int) -> None:
        left = self.left
        right = self.right
        up = self.up
        down = self.down
        column = self.column
        size = self.size

        i = up[col]
        while i != col:
            j = self.left[i]
            while j != i:
                size[column[j]] += 1
                down[up[j]] = j
                up[down[j]] = j
                j = self.left[j]
            i = up[i]

        right[left[col]] = col
        left[right[col]] = col
        self.col_active[col] = True

    def select_row(self, row_idx: int) -> bool:
        node = self.row_head[row_idx]
        j = node
        while True:
            col = self.column[j]
            if not self.col_active[col]:
                return False
            self.cover(col)
            j = self.right[j]
            if j == node:
                break
        return True

    def _has_contradiction(self) -> bool:
        col = self.right[0]
        while col != 0:
            if self.size[col] == 0:
                return True
            col = self.right[col]
        return False

    def _search(self, telemetry: Optional[Telemetry]) -> bool:
        if self.solutions >= self.limit:
            return True

        col = self.right[0]
        if col == 0:
            self.solutions += 1
            if self.collect_solution and self.first_solution_rows is None:
                self.first_solution_rows = self.fixed_rows + self.solution_stack.copy()
            return self.solutions >= self.limit

        # Choose column with minimum size (MRV)
        best_col = col
        best_size = self.size[col]
        c = self.right[col]
        while c != 0:
            if self.size[c] < best_size:
                best_size = self.size[c]
                best_col = c
                if best_size <= 1:
                    break
            c = self.right[c]

        if best_size == 0:
            return False

        self.cover(best_col)
        r = self.down[best_col]
        while r != best_col:
            row_idx = self.row_id[r]
            self.solution_stack.append(row_idx)
            if telemetry is not None:
                telemetry.nodes_expanded += 1

            j = self.right[r]
            while j != r:
                self.cover(self.column[j])
                j = self.right[j]

            if self._search(telemetry):
                return True

            j = self.left[r]
            while j != r:
                self.uncover(self.column[j])
                j = self.left[j]

            self.solution_stack.pop()
            if self.solutions >= self.limit:
                return True
            r = self.down[r]

        self.uncover(best_col)
        return False

    def count(
        self,
        grid: List[int],
        limit: int,
        telemetry: Optional[Telemetry],
        collect_solution: bool,
    ) -> int:
        self.solutions = 0
        self.limit = max(1, limit)
        self.collect_solution = collect_solution
        self.first_solution_rows = None
        self.solution_stack.clear()
        self.fixed_rows = []

        # Apply givens
        for idx, value in enumerate(grid):
            if value:
                row_idx = idx * 9 + (value - 1)
                if not self.select_row(row_idx):
                    return 0
                self.fixed_rows.append(row_idx)

        if self._has_contradiction():
            return 0

        self._search(telemetry)
        return self.solutions


def count_solutions(
    grid: List[int],
    limit: int,
    telemetry: Optional[Telemetry] = None,
    *_,
    **__,
) -> int:
    """Count Sudoku solutions using DLX, stopping after ``limit`` solutions."""
    solver = ExactCoverSolver()
    return solver.count(grid, limit, telemetry, collect_solution=False)


def solve_single_solution(grid: List[int]) -> List[int]:
    """Return one solved grid for the provided puzzle using DLX."""
    solver = ExactCoverSolver()
    solver.count(grid, limit=1, telemetry=None, collect_solution=True)
    if solver.first_solution_rows is None:
        raise RuntimeError("Failed to find a solution for the given grid.")

    solved = list(grid)
    for row_idx in solver.first_solution_rows:
        cell = _ROW_TO_CELL[row_idx]
        digit = _ROW_TO_DIGIT[row_idx]
        solved[cell] = digit
    return solved


__all__ = ["count_solutions", "solve_single_solution"]

