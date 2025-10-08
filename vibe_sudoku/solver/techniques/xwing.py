from __future__ import annotations

from typing import Dict, List, Tuple
import itertools
from itertools import combinations

from vibe_sudoku.core.bitmask import BIT, DIGITS
from vibe_sudoku.core.grid import COL_UNITS, I_TO_RC, ROW_UNITS
from vibe_sudoku.core.utils import now_ms
from ..state import SudokuState


# Helper to standardize logging with duration
def _xwing_log(log, step_counter, units, digit, eliminations, started_ms):
    entry = {
        "step": (step_counter.__setitem__(0, step_counter[0] + 1) or step_counter[0]),
        "technique": "X-Wing",
        "digit": digit,
        "units": units,
        "eliminations": eliminations,
        "duration_ms": max(0, now_ms() - started_ms),
    }
    log.append(entry)
    return True

def apply_xwing(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 160,
    max_patterns: int | None = None,
) -> bool:
    """Apply the X-Wing technique across rows and columns."""

    t0 = now_ms()
    progressed = False
    patterns_found = 0

    def _log_step(units: Dict[str, List[str]], digit: int, eliminations: List[dict]) -> bool:
        nonlocal progressed, patterns_found
        progressed = True
        step_counter[0] += 1
        log.append(
            {
                "step": step_counter[0],
                "technique": "X-Wing",
                "units": units,
                "digit": digit,
                "placements": [],
                "eliminations": eliminations,
                "state": {
                    "remaining_zeros": state.remaining_zeros,
                    "singles_in_queue": len(state.singles_queue),
                },
                "duration_ms": max(1, now_ms() - t0),
            }
        )
        patterns_found += 1
        return max_patterns is not None and patterns_found >= max_patterns

    # Row-based X-Wing
    for d in DIGITS:
        bitd = BIT[d - 1]
        candidate_rows: List[Tuple[int, Tuple[int, int]]] = []
        for r in range(9):
            cols = [c for c in range(9) if state.grid[r * 9 + c] == 0 and (state.cand[r * 9 + c] & bitd)]
            if len(cols) == 2:
                candidate_rows.append((r, (cols[0], cols[1])))
        for (r1, cols1), (r2, cols2) in combinations(candidate_rows, 2):
            if cols1 != cols2:
                continue
            c1, c2 = cols1
            eliminations: List[dict] = []
            for r in range(9):
                if r in (r1, r2):
                    continue
                for c in (c1, c2):
                    idx = r * 9 + c
                    if state.grid[idx] != 0 or not (state.cand[idx] & bitd):
                        continue
                    if not state.eliminate(idx, d):
                        return False
                    eliminations.append({"cell": f"r{r + 1}c{c + 1}", "digit": d})
            if eliminations:
                units = {
                    "rows": [f"r{r1 + 1}", f"r{r2 + 1}"],
                    "cols": [f"c{c1 + 1}", f"c{c2 + 1}"],
                }
                if _xwing_log(log, step_counter, units, d, eliminations, t0):
                    return True
        if now_ms() - t0 > time_budget_ms:
            return progressed

    # Column-based X-Wing
    for d in DIGITS:
        bitd = BIT[d - 1]
        candidate_cols: List[Tuple[int, Tuple[int, int]]] = []
        for c in range(9):
            rows = [r for r in range(9) if state.grid[r * 9 + c] == 0 and (state.cand[r * 9 + c] & bitd)]
            if len(rows) == 2:
                candidate_cols.append((c, (rows[0], rows[1])))
        for (c1, rows1), (c2, rows2) in combinations(candidate_cols, 2):
            if rows1 != rows2:
                continue
            r1, r2 = rows1
            eliminations = []
            for c in range(9):
                if c in (c1, c2):
                    continue
                for r in (r1, r2):
                    idx = r * 9 + c
                    if state.grid[idx] != 0 or not (state.cand[idx] & bitd):
                        continue
                    if not state.eliminate(idx, d):
                        return False
                    eliminations.append({"cell": f"r{r + 1}c{c + 1}", "digit": d})
            if eliminations:
                units = {
                    "cols": [f"c{c1 + 1}", f"c{c2 + 1}"],
                    "rows": [f"r{r1 + 1}", f"r{r2 + 1}"],
                }
                if _xwing_log(log, step_counter, units, d, eliminations, t0):
                    return True
        if now_ms() - t0 > time_budget_ms:
            return progressed

    return progressed

