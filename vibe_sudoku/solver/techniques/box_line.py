from __future__ import annotations

from typing import Dict, List

from vibe_sudoku.core.bitmask import BIT, DIGITS
from vibe_sudoku.core.grid import BOX_UNITS, CELL_UNITS_IDX, COL_UNITS, ROW_UNITS, UNITS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

def apply_box_line_reduction(state: SudokuState, log: List[dict], step_counter: List[int], time_budget_ms: int = 120) -> bool:

    """

    Box-Line Reduction: pointing & claiming.

    Returns True if progress was made.

    """

    t0 = now_ms()

    progressed = False

    # Pointing (within a box, candidates for d confined to one row or one col)

    for b_idx, box in enumerate(BOX_UNITS):

        # index for unit: 18 + box-index

        box_u = 18 + b_idx

        # build digit -> cells list inside this box

        for d in DIGITS:

            bitd = BIT[d-1]

            cells = [i for i in box if state.grid[i] == 0 and (state.cand[i] & bitd)]

            if len(cells) <= 1:

                continue

            rows = {i_to_rc(i)[0] for i in cells}

            cols = {i_to_rc(i)[1] for i in cells}

            if len(rows) == 1:

                r = rows.pop()

                # eliminate d from row r outside the box

                elim_list = []

                for i in ROW_UNITS[r]:

                    if i not in box and state.grid[i] == 0 and (state.cand[i] & bitd):

                        if not state.eliminate(i, d):

                            return False

                        elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": d})

                if elim_list:

                    progressed = True

                    step_counter[0] += 1

                    log.append({

                        "step": step_counter[0],

                        "technique": "Box-Line Reduction",

                        "units": {"box": f"b{b_idx+1}", "row": f"r{r+1}"},

                        "digit": d,

                        "placements": [],

                        "eliminations": elim_list,

                        "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                        "duration_ms": max(1, now_ms() - t0)

                    })

            elif len(cols) == 1:

                c = cols.pop()

                elim_list = []

                for i in COL_UNITS[c]:

                    if i not in box and state.grid[i] == 0 and (state.cand[i] & bitd):

                        if not state.eliminate(i, d):

                            return False

                        elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": d})

                if elim_list:

                    progressed = True

                    step_counter[0] += 1

                    log.append({

                        "step": step_counter[0],

                        "technique": "Box-Line Reduction",

                        "units": {"box": f"b{b_idx+1}", "col": f"c{c+1}"},

                        "digit": d,

                        "placements": [],

                        "eliminations": elim_list,

                        "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                        "duration_ms": max(1, now_ms() - t0)

                    })

        if now_ms() - t0 > time_budget_ms:

            break

    # Claiming (within a row/col, candidates for d confined to a single box)

    def claiming(unit: List[int], unit_name: str) -> bool:

        nonlocal progressed, t0

        for d in DIGITS:

            bitd = BIT[d-1]

            cells = [i for i in unit if state.grid[i] == 0 and (state.cand[i] & bitd)]

            if len(cells) <= 1:

                continue

            boxes = {CELL_UNITS_IDX[i][2] for i in cells}

            if len(boxes) == 1:

                b_u = list(boxes)[0]

                box = UNITS[b_u]

                elim_list = []

                for i in box:

                    if i not in unit and state.grid[i] == 0 and (state.cand[i] & bitd):

                        if not state.eliminate(i, d):

                            return False

                        elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": d})

                if elim_list:

                    progressed = True

                    step_counter[0] += 1

                    log.append({

                        "step": step_counter[0],

                        "technique": "Box-Line Reduction",

                        "units": {unit_name: unit_name, "box": f"b{b_u-17}"},

                        "digit": d,

                        "placements": [],

                        "eliminations": elim_list,

                        "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                        "duration_ms": max(1, now_ms() - t0)

                    })

            if now_ms() - t0 > time_budget_ms:

                return True

        return False

    for r in range(9):

        if claiming(ROW_UNITS[r], f"r{r+1}"):

            break

    for c in range(9):

        if claiming(COL_UNITS[c], f"c{c+1}"):

            break

    return progressed

