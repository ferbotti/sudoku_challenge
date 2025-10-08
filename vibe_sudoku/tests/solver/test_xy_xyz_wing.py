from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Flexible imports across layouts
try:
    from vibe_sudoku.solver.techniques.xy_wings import apply_xy_wing, apply_xyz_wing
    from vibe_sudoku.tests.fixtures.wing_cases import make_xy_wing_center, make_xyz_wing_center
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.techniques.xy_wings import apply_xy_wing, apply_xyz_wing
    from vibe_sudoku.vibe_sudoku.tests.fixtures.wing_cases import make_xy_wing_center, make_xyz_wing_center

from typing import List

def _bit(d: int) -> int:
    try:
        from vibe_sudoku.core.bitmask import BIT
    except ModuleNotFoundError:
        from vibe_sudoku.vibe_sudoku.core.bitmask import BIT
    return BIT[d-1]

def test_xy_wing_eliminates_block_targets_and_logs():
    state, meta = make_xy_wing_center()
    b5 = _bit(meta["elim_digit"])

    # Count how many cells in center block have candidate 5 before
    before = [i for i,m in enumerate(state.cand) if (m & b5) != 0]
    assert len(before) >= 4  # at least some targets

    log: List[dict] = []
    step = [0]
    changed = apply_xy_wing(state, log, step)
    assert changed is True
    assert any(e.get("technique") == "XY-Wing" for e in log)

    after = [i for i,m in enumerate(state.cand) if (m & b5) != 0]
    # Pivot/pincers should keep 5 if present there (they aren't), others removed
    assert len(after) < len(before)

def test_xyz_wing_eliminates_block_targets_and_logs():
    state, meta = make_xyz_wing_center()
    b2 = _bit(meta["elim_digit"])

    before = [i for i,m in enumerate(state.cand) if (m & b2) != 0]
    assert len(before) >= 4

    log: List[dict] = []
    step = [0]
    changed = apply_xyz_wing(state, log, step)
    assert changed is True
    assert any(e.get("technique") == "XYZ-Wing" for e in log)

    after = [i for i,m in enumerate(state.cand) if (m & b2) != 0]
    assert len(after) < len(before)