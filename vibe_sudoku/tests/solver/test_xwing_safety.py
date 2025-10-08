from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import pytest

try:
    from vibe_sudoku.solver.state import SudokuState  # flat import
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState  # nested
try:
    from vibe_sudoku.core.types import Telemetry
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
from vibe_sudoku.solver.techniques.pairs_triples import assert_consistency
try:
    from vibe_sudoku.solver.techniques.xwing import apply_xwing
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.techniques.xwing import apply_xwing

GRID = [
    0,0,0, 2,0,0, 0,6,0,
    0,0,0, 0,0,3, 0,0,0,
    0,0,1, 0,0,0, 0,0,0,

    0,0,0, 0,6,0, 0,0,0,
    0,0,0, 0,0,0, 0,0,0,
    0,0,0, 0,0,0, 0,0,0,

    0,0,0, 0,0,0, 0,0,0,
    0,0,0, 0,0,0, 0,0,0,
    0,0,0, 0,0,0, 0,0,0,
]

def test_xwing_safety_invariants():
    state = SudokuState(list(GRID), telemetry=Telemetry())
    before_cand = tuple(state.cand)
    before_grid = tuple(state.grid)

    log = []
    step = [0]
    progressed = apply_xwing(state, log, step, time_budget_ms=50, max_patterns=1)

    assert_consistency(state)

    after_cand = tuple(state.cand)
    assert all((a & b) == a for a, b in zip(after_cand, before_cand)), "X-Wing should only eliminate candidates"
    assert tuple(state.grid) == before_grid, "X-Wing should not assign directly"
    assert isinstance(progressed, bool)