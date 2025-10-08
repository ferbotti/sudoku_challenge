from __future__ import annotations

import sys
from pathlib import Path

# Ensure repository root is on sys.path
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import pytest

# Robust imports: flat layout first, then nested layout fallback
try:
    from vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.solver.techniques.pairs_triples import (
        apply_hidden_pairs,
        apply_hidden_triples,
        apply_naked_pairs,
        apply_naked_triples,
        assert_consistency,
    )
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.solver.techniques.pairs_triples import (
        apply_hidden_pairs,
        apply_hidden_triples,
        apply_naked_pairs,
        apply_naked_triples,
        assert_consistency,
    )

# A simple partially-filled grid (zeros are blanks).
# This grid is used to validate invariants even if a technique does not trigger.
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

def snapshot_cand(state: SudokuState):
    return tuple(state.cand)

@pytest.mark.parametrize("tech", [apply_naked_pairs, apply_hidden_pairs, apply_naked_triples, apply_hidden_triples])
def test_pairs_triples_do_not_break_invariants(tech):
    state = SudokuState(list(GRID), telemetry=Telemetry())
    before_cand = snapshot_cand(state)
    before_grid = tuple(state.grid)

    log = []
    step = [0]
    progressed = tech(state, log, step, time_budget_ms=100)

    # Invariants: internal consistency must hold after any technique application.
    assert_consistency(state)

    # Candidates should only be eliminated (never added); grid should not be assigned by these techniques here.
    after_cand = snapshot_cand(state)
    assert all((a & b) == a for a, b in zip(after_cand, before_cand)), "Candidates should only be eliminated, not added"
    assert tuple(state.grid) == before_grid, "These techniques should not assign digits directly in this grid"
    assert isinstance(progressed, bool)