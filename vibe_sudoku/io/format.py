from __future__ import annotations

from typing import List


def fmt_grid_lines(grid: List[int]) -> List[str]:
    """Return 9 lines, 9 space-separated digits each; zeros for empties."""
    lines = []
    for r in range(9):
        row = grid[r * 9:(r + 1) * 9]
        lines.append(" ".join(str(x) for x in row))
    return lines


def parse_solution_lines(grid: List[int]) -> List[str]:
    """Format the solved grid as nine space-separated digit rows."""
    lines = []
    for r in range(9):
        row = grid[r * 9:(r + 1) * 9]
        lines.append(" ".join(str(x if x != 0 else 0) for x in row))
    return lines


__all__ = [
    "fmt_grid_lines",
    "parse_solution_lines",
]
