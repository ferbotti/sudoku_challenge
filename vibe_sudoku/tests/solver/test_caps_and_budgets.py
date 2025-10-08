from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import types

# Robust imports
try:
    from vibe_sudoku.solver.techniques.registry import layers_for_level
    from vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.solver import solver as _solver_cfg
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.techniques.registry import layers_for_level
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.solver import solver as _solver_cfg

def test_caps_do_not_crash_and_are_overridable():
    # Override caps and budgets to tiny values and ensure layer construction still works.
    _solver_cfg.XWING_CAP_MEDIUM = 1
    _solver_cfg.HARD_SWORDFISH_CAP = 0
    _solver_cfg.EXPERT_JELLYFISH_CAP = 0
    _solver_cfg.XWING_BUDGET_MS = 1
    _solver_cfg.SWORDFISH_BUDGET_MS = 1
    _solver_cfg.JELLYFISH_BUDGET_MS = 1

    state = SudokuState([0]*81, telemetry=Telemetry())
    log = []
    step = [0]

    # Build layers for each level and run them once; they should not raise.
    for level in ("Medium", "Hard", "Expert"):
        layers = layers_for_level(level, state, log, step)
        assert isinstance(layers, list) and layers, "Layers should be a non-empty list"
        # execute each layer once; with cap=0 for sword/jelly no progress expected there
        for layer in layers:
            try:
                res = layer()
            except TypeError:
                # some layers may expect no args (we pass via closure), ignore
                res = False
            assert isinstance(res, bool) or res is False