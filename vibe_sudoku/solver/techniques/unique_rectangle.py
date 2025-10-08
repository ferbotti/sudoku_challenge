from __future__ import annotations

from typing import Dict, List, Tuple
import itertools

from vibe_sudoku.core.bitmask import ALL_MASK, BIT, DIGITS, mask_to_digits, popcount
from vibe_sudoku.core.grid import PEERS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

def apply_unique_rectangle_type1(state: SudokuState, log: List[dict], step_counter: List[int], time_budget_ms: int = 160) -> bool:

    """

    Unique Rectangle (Type 1):

    Find a rectangle across two rows and two columns involving digits {a,b}, where three corners are

    bivalue {a,b} and the fourth corner also contains {a,b} plus extra(s). Eliminate the extras.

    """

    t0 = now_ms()

    progressed = False

    for r1, r2 in itertools.combinations(range(9), 2):

        for c1, c2 in itertools.combinations(range(9), 2):

            cells = [r1*9 + c1, r1*9 + c2, r2*9 + c1, r2*9 + c2]

            cand_sets = []

            filled = False

            for i in cells:

                if state.grid[i] != 0:

                    filled = True

                    break

                cand_sets.append(state.cand[i])

            if filled:

                continue

            # Find digits a,b s.t. at least three cells are exactly {a,b}

            bivals = [m for m in cand_sets if popcount(m) == 2]

            if len(bivals) < 3:

                continue

            # Intersect bivalue sets to find common pair

            common = ALL_MASK

            for m in bivals:

                common &= m

            if popcount(common) != 2:

                continue

            a, b = mask_to_digits(common)

            target_mask = BIT[a-1] | BIT[b-1]

            # Find a cell among the four that has extra candidates beyond {a,b}

            elim_list = []

            for i, m in zip(cells, cand_sets):

                if (m & target_mask) == target_mask and m != target_mask:

                    # eliminate extras

                    extras = m & ~target_mask

                    for d in mask_to_digits(extras):

                        if not state.eliminate(i, d):

                            return False

                    elim_list.append(f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}")

            if elim_list:

                progressed = True

                step_counter[0] += 1

                log.append({

                    "step": step_counter[0],

                    "technique": "Unique Rectangle",

                    "pattern_cells": [f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}" for i in cells],

                    "placements": [],

                    "eliminations": [{"cell": cell, "digit": None} for cell in elim_list],

                    "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                    "duration_ms": max(1, now_ms() - t0)

                })

            if now_ms() - t0 > time_budget_ms:

                return progressed

    return progressed







def apply_unique_rectangle_type2(state: SudokuState, log: list, step_counter: list, time_budget_ms: int = 160) -> bool:
    """Stub for UR Type 2 (no-op placeholder)."""
    return False

def apply_unique_rectangle_type3(state: SudokuState, log: list, step_counter: list, time_budget_ms: int = 160) -> bool:
    """Stub for UR Type 3 (no-op placeholder)."""
    return False

def apply_unique_rectangle_type4(state: SudokuState, log: list, step_counter: list, time_budget_ms: int = 160) -> bool:
    """Stub for UR Type 4 (no-op placeholder)."""
    return False
