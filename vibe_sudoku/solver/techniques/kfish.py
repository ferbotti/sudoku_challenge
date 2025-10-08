from __future__ import annotations

from itertools import combinations
from typing import Iterable, List, Tuple

from vibe_sudoku.core.bitmask import BIT, DIGITS
from vibe_sudoku.core.utils import now_ms
from ..state import SudokuState


def _row_signatures(state: SudokuState, d_bit: int) -> List[int]:
    sig = [0] * 9
    for r in range(9):
        m = 0
        base = r * 9
        for c in range(9):
            i = base + c
            if state.grid[i] == 0 and (state.cand[i] & d_bit):
                m |= (1 << c)
        sig[r] = m
    return sig


def _col_signatures(state: SudokuState, d_bit: int) -> List[int]:
    sig = [0] * 9
    for c in range(9):
        m = 0
        for r in range(9):
            i = r * 9 + c
            if state.grid[i] == 0 and (state.cand[i] & d_bit):
                m |= (1 << r)
        sig[c] = m
    return sig


def _apply_kfish_once(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    k: int,
    by_rows: bool,
    time_budget_ms: int,
    start_ms: int,
) -> bool:
    progressed = False

    def _log(units, digit, eliminations):
        entry = {
            "step": (step_counter.__setitem__(0, step_counter[0] + 1) or step_counter[0]),
            "technique": f"{'X-Wing' if k==2 else ('Swordfish' if k==3 else 'Jellyfish' if k==4 else f'{k}-Fish')}",
            "digit": digit,
            "units": units,
            "eliminations": eliminations,
            "duration_ms": max(0, now_ms() - start_ms),
        }
        log.append(entry)
        return True

    for d in DIGITS:
        d_bit = BIT[d - 1]
        sig = _row_signatures(state, d_bit) if by_rows else _col_signatures(state, d_bit)

        # Candidate units: each must have between 1 and k positions
        candidates = [u for u in range(9) if 1 <= sig[u].bit_count() <= k]
        if len(candidates) < k:
            continue

        for units in combinations(candidates, k):
            if now_ms() - start_ms > time_budget_ms:
                return progressed
            union = 0
            for u in units:
                union |= sig[u]
            if union.bit_count() != k:
                continue

            eliminations = []
            if by_rows:
                cols = [c for c in range(9) if (union >> c) & 1]
                keep_rows = set(units)
                for c in cols:
                    for r in range(9):
                        if r in keep_rows:
                            continue
                        idx = r * 9 + c
                        if state.grid[idx] == 0 and (state.cand[idx] & d_bit):
                            if not state.eliminate(idx, d):
                                return False
                            eliminations.append({"cell": f"r{r+1}c{c+1}", "digit": d})
                if eliminations:
                    units_desc = {"rows": [f"r{r+1}" for r in units], "cols": [f"c{c+1}" for c in cols]}
                    if _log(units_desc, d, eliminations):
                        return True
            else:
                rows = [r for r in range(9) if (union >> r) & 1]
                keep_cols = set(units)
                for r in rows:
                    for c in range(9):
                        if c in keep_cols:
                            continue
                        idx = r * 9 + c
                        if state.grid[idx] == 0 and (state.cand[idx] & d_bit):
                            if not state.eliminate(idx, d):
                                return False
                            eliminations.append({"cell": f"r{r+1}c{c+1}", "digit": d})
                if eliminations:
                    units_desc = {"cols": [f"c{c+1}" for c in units], "rows": [f"r{r+1}" for r in rows]}
                    if _log(units_desc, d, eliminations):
                        return True

    return progressed


def apply_kfish(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    k: int,
    time_budget_ms: int = 200,
) -> bool:
    """Generic k-Fish detector (k=2: X-Wing, k=3: Swordfish, k=4: Jellyfish).
    Returns True on first elimination, to align with engine style.
    """
    start_ms = now_ms()
    # try by rows then by cols (split time budget)
    half = max(1, time_budget_ms // 2)
    if _apply_kfish_once(state, log, step_counter, k=k, by_rows=True, time_budget_ms=half, start_ms=start_ms):
        return True
    return _apply_kfish_once(state, log, step_counter, k=k, by_rows=False, time_budget_ms=time_budget_ms - half, start_ms=start_ms)

# -------------------------------------------------
# Finned k-Fish (X-Wing / Swordfish / Jellyfish)
# Reuses the k-Fish scanner with a light "fins" pass.
# -------------------------------------------------

def _apply_finned_kfish_once(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    *,
    k: int,
    by_rows: bool,
    time_budget_ms: int,
    start_ms: int,
) -> bool:
    """
    Heuristic finned k-Fish detector.
    by_rows=True: choose k base rows; pick k columns as base; fins are extra candidates in those rows but in other columns.
    by_rows=False: symmetric (choose k base cols; pick k rows as base).
    We only accept fins that lie entirely inside a single 3x3 box; eliminations happen inside that box at the
    intersection with the selected base houses on the other axis, excluding cells in base houses themselves.
    """
    from vibe_sudoku.core.grid import I_TO_RC  # local import to avoid cycles at module import time

    def _log_finned(units_desc, digit, eliminations, technique_name):
        entry = {
            "step": (step_counter.__setitem__(0, step_counter[0] + 1) or step_counter[0]),
            "technique": technique_name,
            "digit": digit,
            "units": units_desc,
            "eliminations": eliminations,
            "duration_ms": max(0, now_ms() - start_ms),
        }
        log.append(entry)
        return True

    def _sig_rows(d_bit: int) -> List[int]:
        return _row_signatures(state, d_bit)

    def _sig_cols(d_bit: int) -> List[int]:
        return _col_signatures(state, d_bit)

    def _box_index(r: int, c: int) -> int:
        return (r // 3) * 3 + (c // 3)

    def _box_rcs(box: int) -> Tuple[List[int], List[int]]:
        br = (box // 3) * 3
        bc = (box % 3) * 3
        return [br, br + 1, br + 2], [bc, bc + 1, bc + 2]

    progressed = False

    for d in DIGITS:
        if now_ms() - start_ms > time_budget_ms:
            return progressed
        d_bit = BIT[d - 1]
        sig = _sig_rows(d_bit) if by_rows else _sig_cols(d_bit)  # per base house mask of positions on other axis

        # candidate base houses: need at least 1 position; allow up to k+2 to keep combo small
        candidates = [u for u in range(9) if 1 <= sig[u].bit_count() <= k + 2]
        if len(candidates) < k:
            continue

        # choose k base houses (rows or cols)
        for units in combinations(candidates, k):
            if now_ms() - start_ms > time_budget_ms:
                return progressed

            union = 0
            for u in units:
                union |= sig[u]

            m = union.bit_count()
            if m <= k or m > k + 2:
                # exact fish or too many columns/rows; skip (exact handled earlier)
                continue

            # choose k base positions (columns if by_rows, else rows)
            base_positions = [i for i in range(9) if (union >> i) & 1]
            # combinatorial guard
            if len(base_positions) > k + 2:
                continue

            for chosen in combinations(base_positions, k):
                chosen_set = set(chosen)
                # Collect fins: cells inside base houses but not on chosen positions
                fins: List[Tuple[int,int]] = []
                for u in units:
                    mask = sig[u]
                    # positions in this base house
                    poss = [i for i in range(9) if (mask >> i) & 1]
                    for p in poss:
                        if p not in chosen_set:
                            if by_rows:
                                r, c = u, p
                            else:
                                r, c = p, u
                            idx = r * 9 + c
                            if state.grid[idx] == 0 and (state.cand[idx] & d_bit):
                                fins.append((r, c))

                if not fins:
                    continue

                # All fins must lie in the same box
                fin_boxes = { _box_index(r, c) for (r, c) in fins }
                if len(fin_boxes) != 1:
                    continue
                fin_box = next(iter(fin_boxes))

                # Build elimination targets in the fin box at intersections with chosen positions on the other axis,
                # excluding cells in base houses themselves and excluding fin cells
                RB, CB = _box_rcs(fin_box)
                elim_cells: List[Tuple[int,int]] = []
                if by_rows:
                    # chosen are columns; exclude base rows 'units'
                    for c in chosen_set:
                        for r in RB:
                            if r in units:
                                continue
                            idx = r * 9 + c
                            if state.grid[idx] == 0 and (state.cand[idx] & d_bit):
                                # avoid re-adding actual fins (fins are in base rows)
                                elim_cells.append((r, c))
                else:
                    # chosen are rows; exclude base cols 'units'
                    for r in chosen_set:
                        for c in CB:
                            if c in units:
                                continue
                            idx = r * 9 + c
                            if state.grid[idx] == 0 and (state.cand[idx] & d_bit):
                                elim_cells.append((r, c))

                if not elim_cells:
                    continue

                # Apply eliminations
                eliminations = []
                for (r, c) in elim_cells:
                    idx = r * 9 + c
                    if not state.eliminate(idx, d):
                        return False
                    eliminations.append({"cell": f"r{r+1}c{c+1}", "digit": d})

                technique_name = f"Finned {'X-Wing' if k==2 else ('Swordfish' if k==3 else 'Jellyfish' if k==4 else f'{k}-Fish')}"
                if by_rows:
                    units_desc = {
                        "rows": [f"r{r+1}" for r in units],
                        "cols": [f"c{c+1}" for c in sorted(chosen_set)],
                        "fin_box": f"b{fin_box+1}",
                    }
                else:
                    units_desc = {
                        "cols": [f"c{c+1}" for c in units],
                        "rows": [f"r{r+1}" for r in sorted(chosen_set)],
                        "fin_box": f"b{fin_box+1}",
                    }

                if _log_finned(units_desc, d, eliminations, technique_name):
                    return True

    return progressed
