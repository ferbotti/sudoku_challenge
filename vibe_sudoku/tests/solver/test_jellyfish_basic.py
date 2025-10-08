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
    from vibe_sudoku.solver.techniques.jellyfish import apply_jellyfish
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.solver.techniques.jellyfish import apply_jellyfish

from vibe_sudoku.core.bitmask import BIT

def _bit(d: int) -> int:
    return BIT[d-1]

def test_jellyfish_synthetic_row_based_elimination():
    state = SudokuState([0]*81, telemetry=Telemetry())
    d = 7
    d_bit = _bit(d)

    rows = [0,2,5,8]
    cols = [1,3,6,8]

    # Shape candidates: rows in 'rows' keep digit only in 'cols'; other rows have digit everywhere
    for r in range(9):
        for c in range(9):
            idx = r*9 + c
            if r in rows and c in cols:
                state.cand[idx] |= d_bit
            elif r in rows and c not in cols:
                if state.cand[idx] & d_bit:
                    state.cand[idx] ^= d_bit
            else:
                state.cand[idx] |= d_bit

    log = []
    step = [0]
    progressed = apply_jellyfish(state, log, step, time_budget_ms=240)

    assert progressed, "Jellyfish should detect and eliminate in synthetic setup"
    assert any(entry.get("technique") == "Jellyfish" for entry in log), "Technique should be logged as Jellyfish"
    elim_cells = {e["cell"] for entry in log for e in entry.get("eliminations", [])}
    # There must be at least one elimination in selected columns but on rows NOT in the fish rows
    assert any(
        (cell.startswith("r") and any(cell.endswith(f"c{c+1}") for c in cols) and not any(cell.startswith(f"r{r+1}") for r in rows))
        for cell in elim_cells
    )