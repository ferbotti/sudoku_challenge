from __future__ import annotations

from typing import List

from vibe_sudoku.core.utils import seed_to_rngs


_BASE_PATTERN = [[(r * 3 + r // 3 + c) % 9 for c in range(9)] for r in range(9)]


def _shuffle_groups(indices: List[int], rng) -> List[int]:
    groups = [indices[i : i + 3] for i in range(0, 9, 3)]
    rng.shuffle(groups)
    return [item for group in groups for item in group]


def generate_complete_solution(seed: int) -> List[int]:
    """Generate a solved Sudoku grid via Latin base pattern shuffling."""
    rng_sol, _ = seed_to_rngs(seed)

    rows = _shuffle_groups(list(range(9)), rng_sol)
    cols = _shuffle_groups(list(range(9)), rng_sol)
    digits = list(range(9))
    rng_sol.shuffle(digits)

    grid: List[int] = [0] * 81
    for r in range(9):
        base_row = _BASE_PATTERN[rows[r]]
        for c in range(9):
            grid[r * 9 + c] = digits[base_row[cols[c]]] + 1
    return grid


__all__ = ["generate_complete_solution"]
