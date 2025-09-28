from __future__ import annotations

from typing import List

from vibe_sudoku.core.bitmask import BIT
from vibe_sudoku.core.grid import UNITS
from vibe_sudoku.core.utils import now_ms
from ..state import SudokuState


def apply_hidden_singles(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 200,
) -> bool:
    """Process hidden singles by ensuring candidates are queued and drained."""

    start_ms = now_ms()

    if state.process_singles_queue(log, step_counter, time_budget_ms=time_budget_ms):
        return True

    existing = {(cell, digit) for cell, digit, _ in state.singles_queue}
    queued = 0

    for unit_idx, unit in enumerate(UNITS):
        if now_ms() - start_ms > time_budget_ms:
            break
        counts = state.unit_counts[unit_idx]
        for digit_idx, count in enumerate(counts):
            if count != 1:
                continue
            bit = BIT[digit_idx]
            for cell in unit:
                if state.grid[cell] == 0 and (state.cand[cell] & bit):
                    key = (cell, digit_idx + 1)
                    if key not in existing:
                        state.singles_queue.append((cell, digit_idx + 1, "Hidden Single"))
                        existing.add(key)
                        queued += 1
                    break

    if queued == 0:
        return False

    return state.process_singles_queue(log, step_counter, time_budget_ms=time_budget_ms)


__all__ = ["apply_hidden_singles"]
