from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Robust imports for nested package layouts
try:
    from vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.solver.techniques.swordfish import apply_swordfish
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.solver.techniques.swordfish import apply_swordfish

from vibe_sudoku.core.bitmask import BIT

def _bit(d: int) -> int:
    return BIT[d-1]

def test_swordfish_synthetic_row_based_elimination():
    # Start from empty grid to manipulate candidate masks directly (synthetic).
    state = SudokuState([0]*81, telemetry=Telemetry())
    d = 5  # target digit for Swordfish
    d_bit = _bit(d)

    # Ensure all cells initially allow d (in empty grid they do).
    # Build a Swordfish on rows r1=0, r2=3, r3=6 with columns c1=1,c2=4,c3=7.
    rows = [0,3,6]
    cols = [1,4,7]

    # Restrict those three rows to have d only in the chosen three columns
    # and allow other rows to also have d in those columns (so eliminations exist).
    for r in range(9):
        for c in range(9):
            idx = r*9 + c
            if r in rows and c in cols:
                # keep d as candidate
                state.cand[idx] |= d_bit
            elif r in rows and c not in cols:
                # remove d from other columns of these rows
                if state.cand[idx] & d_bit:
                    state.cand[idx] ^= d_bit
            else:
                # For other rows: leave d as candidate everywhere for simplicity
                state.cand[idx] |= d_bit

    log = []
    step = [0]
    progressed = apply_swordfish(state, log, step, time_budget_ms=200)

    assert progressed, "Swordfish should detect and eliminate in synthetic setup"
    assert any(entry.get("technique") == "Swordfish" for entry in log), "Technique should be logged as Swordfish"
    # Confirm that at least one elimination happened in rows not in {0,3,6} but in columns {1,4,7}
    elim_cells = {e["cell"] for entry in log for e in entry.get("eliminations", [])}
    assert any((cell.startswith("r") and any(cell.endswith(f"c{c+1}") for c in cols) and not any(cell.startswith(f"r{r+1}") for r in rows)) for cell in elim_cells)