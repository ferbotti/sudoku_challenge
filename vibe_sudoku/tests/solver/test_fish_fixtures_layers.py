from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Robust imports across layouts
try:
    from vibe_sudoku.solver.techniques.registry import layers_for_level
    from vibe_sudoku.tests.fixtures.fish_cases import (
        make_xwing_rows, make_swordfish_rows, make_jellyfish_rows,
    )
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.techniques.registry import layers_for_level
    from vibe_sudoku.vibe_sudoku.tests.fixtures.fish_cases import (
        make_xwing_rows, make_swordfish_rows, make_jellyfish_rows,
    )

def run_layers_till_idle(level: str, state, log, step, max_loops=30):
    layers = layers_for_level(level, state, log, step)
    loop = 0
    progressed = True
    while progressed and loop < max_loops:
        progressed = False
        for layer in layers:
            if layer():
                progressed = True
        loop += 1
    return any(isinstance(e, dict) and e.get("technique") for e in log)

def test_fixture_xwing_detected_by_layers():
    state, meta = make_xwing_rows()
    log, step = [], [0]
    assert run_layers_till_idle("Medium", state, log, step)
    assert any("X-Wing" in e.get("technique","") for e in log)

def test_fixture_swordfish_detected_by_layers():
    state, meta = make_swordfish_rows()
    log, step = [], [0]
    assert run_layers_till_idle("Hard", state, log, step)
    assert any("Swordfish" in e.get("technique","") for e in log)

def test_fixture_jellyfish_detected_by_layers():
    state, meta = make_jellyfish_rows()
    log, step = [], [0]
    assert run_layers_till_idle("Expert", state, log, step)
    assert any("Jellyfish" in e.get("technique","") for e in log)