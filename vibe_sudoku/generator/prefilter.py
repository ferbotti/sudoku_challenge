from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

_MASK_ALL = 0x1FF


@dataclass(slots=True)
class PrefilterStats:
    valid: bool
    singles: int
    row_counts: List[int]
    col_counts: List[int]
    box_counts: List[int]
    row_masks: List[int]
    col_masks: List[int]
    box_masks: List[int]
    empties: List[int]


def prefilter_grid(grid: Sequence[int]) -> PrefilterStats:
    """Compute row/column/box masks and quick diagnostics for a Sudoku grid."""
    row_masks = [0] * 9
    col_masks = [0] * 9
    box_masks = [0] * 9
    row_counts = [0] * 9
    col_counts = [0] * 9
    box_counts = [0] * 9
    empties: List[int] = []

    valid = True

    for idx, value in enumerate(grid):
        r = idx // 9
        c = idx % 9
        b = (r // 3) * 3 + (c // 3)
        if value:
            bit = 1 << (value - 1)
            if (row_masks[r] & bit) or (col_masks[c] & bit) or (box_masks[b] & bit):
                valid = False
                continue
            row_masks[r] |= bit
            col_masks[c] |= bit
            box_masks[b] |= bit
            row_counts[r] += 1
            col_counts[c] += 1
            box_counts[b] += 1
        else:
            empties.append(idx)

    singles = 0
    if valid:
        for idx in empties:
            r = idx // 9
            c = idx % 9
            b = (r // 3) * 3 + (c // 3)
            mask = ~(row_masks[r] | col_masks[c] | box_masks[b]) & _MASK_ALL
            if mask == 0:
                valid = False
                break
            if mask & (mask - 1) == 0:
                singles += 1

    return PrefilterStats(
        valid=valid,
        singles=singles,
        row_counts=row_counts,
        col_counts=col_counts,
        box_counts=box_counts,
        row_masks=row_masks,
        col_masks=col_masks,
        box_masks=box_masks,
        empties=empties,
    )


def _min_band_counts(counts: List[int]) -> int:
    return min(counts[i] + counts[i + 1] + counts[i + 2] for i in (0, 3, 6))


def passes_easy_prefilter(stats: PrefilterStats, min_singles: int = 1) -> bool:
    """Heuristic acceptance gate for Easy-level puzzle candidates."""
    if not stats.valid:
        return False

    if stats.singles < min_singles:
        return False

    if min(stats.row_counts) < 2 or min(stats.col_counts) < 2:
        return False

    if _min_band_counts(stats.row_counts) < 6:
        return False

    if _min_band_counts(stats.col_counts) < 6:
        return False

    return True


__all__ = ["PrefilterStats", "prefilter_grid", "passes_easy_prefilter"]
