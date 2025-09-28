from __future__ import annotations

from typing import Dict, List
import itertools

from vibe_sudoku.core.bitmask import BIT, DIGITS, mask_to_digits, popcount
from vibe_sudoku.core.grid import PEERS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

def apply_xy_wing(state: SudokuState, log: List[dict], step_counter: List[int], time_budget_ms: int = 160) -> bool:

    """

    XY-Wing detection:

    Pivot cell with candidates {x,y}. Two wings: {x,z} and {y,z}, both seeing the pivot.

    Eliminate z from cells that see both wings.

    """

    t0 = now_ms()

    progressed = False

    # Collect bivalue cells

    bivals = [i for i in range(81) if state.grid[i] == 0 and popcount(state.cand[i]) == 2]

    for pivot in bivals:

        pv_mask = state.cand[pivot]

        digits_xy = mask_to_digits(pv_mask)

        if len(digits_xy) != 2:

            continue

        x, y = digits_xy

        peers_pivot = PEERS[pivot]

        # Wings must be bivalue cells in peers with pairs (x,z) and (y,z)

        for wing1 in (i for i in peers_pivot if state.grid[i] == 0 and popcount(state.cand[i]) == 2):

            w1_mask = state.cand[wing1]

            if not (w1_mask & BIT[x-1]) and not (w1_mask & BIT[y-1]):

                continue

            for wing2 in (j for j in peers_pivot if j != wing1 and state.grid[j] == 0 and popcount(state.cand[j]) == 2):

                w2_mask = state.cand[wing2]

                # Identify z

                # wing1 has (x,z) or (y,z); wing2 has the other with same z

                # Try both assignments:

                pair1 = mask_to_digits(w1_mask)

                pair2 = mask_to_digits(w2_mask)

                if len(pair1) != 2 or len(pair2) != 2:

                    continue

                # Determine if XY-wing pattern exists with common z

                for a, b in ((x, y), (y, x)):

                    if a in pair1 and b in pair2:

                        z_candidates1 = [d for d in pair1 if d != a]

                        z_candidates2 = [d for d in pair2 if d != b]

                        if z_candidates1 and z_candidates2 and z_candidates1[0] == z_candidates2[0]:

                            z = z_candidates1[0]

                            # eliminate z from intersection of peers of wing1 and wing2

                            elim_cells = (PEERS[wing1] & PEERS[wing2]) - {pivot}

                            elim_list = []

                            for i in elim_cells:

                                if state.grid[i] == 0 and (state.cand[i] & BIT[z-1]):

                                    if not state.eliminate(i, z):

                                        return False

                                    elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": z})

                            if elim_list:

                                progressed = True

                                step_counter[0] += 1

                                log.append({

                                    "step": step_counter[0],

                                    "technique": "XY-Wing",

                                    "pattern_cells": [

                                        f"r{i_to_rc(pivot)[0]+1}c{i_to_rc(pivot)[1]+1}",

                                        f"r{i_to_rc(wing1)[0]+1}c{i_to_rc(wing1)[1]+1}",

                                        f"r{i_to_rc(wing2)[0]+1}c{i_to_rc(wing2)[1]+1}",

                                    ],

                                    "placements": [],

                                    "eliminations": elim_list,

                                    "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                                    "duration_ms": max(1, now_ms() - t0)

                                })

                                if now_ms() - t0 > time_budget_ms:

                                    return True

        if now_ms() - t0 > time_budget_ms:

            return progressed

    return progressed



