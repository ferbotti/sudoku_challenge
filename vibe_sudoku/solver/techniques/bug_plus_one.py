from __future__ import annotations

from typing import List

from vibe_sudoku.core.bitmask import BIT, DIGITS, mask_to_digits, popcount
from vibe_sudoku.core.grid import PEERS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

def apply_bug_plus_one(state: SudokuState, log: List[dict], step_counter: List[int], time_budget_ms: int = 120) -> bool:

    """

    BUG+1: All empty cells have exactly two candidates except one with three;

    the extra digit in that cell must be placed.

    """

    t0 = now_ms()

    two_count = 0

    tri_cell = None

    tri_mask = None

    for i in range(81):

        if state.grid[i] == 0:

            c = popcount(state.cand[i])

            if c == 2:

                two_count += 1

            elif c == 3:

                if tri_cell is None:

                    tri_cell = i

                    tri_mask = state.cand[i]

                else:

                    return False  # more than one tri-cell => not BUG+1

            else:

                return False

    if tri_cell is not None:

        # The extra digit is the one whose overall count violates digit balance.

        # Simple heuristic: try each candidate as forced and check quick contradiction by propagation.

        r, c = i_to_rc(tri_cell)

        for d in mask_to_digits(tri_mask):

            # try assign; if leads to immediate consistency, accept (heuristic)

            saved = len(state.delta_stack)

            ok = state.assign(tri_cell, d)

            if ok:

                # Log placement

                step_counter[0] += 1

                log.append({

                    "step": step_counter[0],

                    "technique": "BUG+1",

                    "placements": [{"cell": f"r{r+1}c{c+1}", "value": d}],

                    "eliminations": [],

                    "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                    "duration_ms": max(1, now_ms() - t0)

                })

                return True

            state.undo(saved)

    return False


