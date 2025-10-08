
from __future__ import annotations

from typing import Dict, List, Tuple

try:
    from vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.core.bitmask import BIT
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.core.bitmask import BIT

def _bit(d: int) -> int:
    return BIT[d-1]

def make_xwing_rows(d: int = 5, rows=(0, 4), cols=(1, 7)) -> Tuple[SudokuState, dict]:
    state = SudokuState([0]*81, telemetry=Telemetry())
    b = _bit(d)
    for i in range(81):
        state.cand[i] |= b
    rows = list(rows); cols = list(cols)
    for r in range(9):
        for c in range(9):
            idx = r*9 + c
            if r in rows and c in cols:
                continue
            if r in rows and c not in cols:
                if state.cand[idx] & b:
                    state.cand[idx] ^= b
    meta = {"type": "xwing_rows", "d": d, "rows": rows, "cols": cols}
    return state, meta

def make_swordfish_rows(d: int = 5, rows=(0, 3, 6), cols=(1, 4, 7)) -> Tuple[SudokuState, dict]:
    state = SudokuState([0]*81, telemetry=Telemetry())
    b = _bit(d)
    for i in range(81):
        state.cand[i] |= b
    rows = list(rows); cols = list(cols)
    for r in range(9):
        for c in range(9):
            idx = r*9 + c
            if r in rows and c in cols:
                continue
            if r in rows and c not in cols:
                if state.cand[idx] & b:
                    state.cand[idx] ^= b
    meta = {"type": "swordfish_rows", "d": d, "rows": rows, "cols": cols}
    return state, meta

def make_jellyfish_rows(d: int = 7, rows=(0, 2, 5, 8), cols=(1, 3, 6, 8)) -> Tuple[SudokuState, dict]:
    state = SudokuState([0]*81, telemetry=Telemetry())
    b = _bit(d)
    for i in range(81):
        state.cand[i] |= b
    rows = list(rows); cols = list(cols)
    for r in range(9):
        for c in range(9):
            idx = r*9 + c
            if r in rows and c in cols:
                continue
            if r in rows and c not in cols:
                if state.cand[idx] & b:
                    state.cand[idx] ^= b
    meta = {"type": "jellyfish_rows", "d": d, "rows": rows, "cols": cols}
    return state, meta
