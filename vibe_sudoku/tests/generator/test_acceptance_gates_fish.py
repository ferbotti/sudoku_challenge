from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

# Robust imports across different layouts
try:
    from vibe_sudoku.solver.solver import verify_techniques_and_score as verify
    from vibe_sudoku.solver import solver as _cfg
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.solver import verify_techniques_and_score as verify
    from vibe_sudoku.vibe_sudoku.solver import solver as _cfg

class DummyOutcome:
    def __init__(self, score=50, steps=60, max_tech_rank=6, techs=None, xwing_count=0):
        self.score = score
        self.steps = steps
        self.max_tech_rank = max_tech_rank
        self.techniques_used = list(techs or [])
        self.xwing_count = xwing_count
    def recompute_metrics(self):
        pass

BANDS = {
    "Easy": (0, 9999),
    "Medium": (0, 9999),
    "Hard": (0, 9999),
    "Expert": (0, 9999),
}

def test_require_swordfish_hard_gate_blocks_when_missing():
    _cfg.REQUIRE_SWORDFISH_HARD = True
    out = DummyOutcome(techs=["Hidden Pair", "X-Wing"])
    ok, reason = verify(out, target_level="Hard", bands=BANDS, require_medium_usage=False, score_mode="strict", initial_clue_count=30)
    assert ok is False and "swordfish_required" in reason

def test_require_swordfish_hard_gate_allows_when_present():
    _cfg.REQUIRE_SWORDFISH_HARD = True
    out = DummyOutcome(techs=["Hidden Pair", "Swordfish"])
    ok, reason = verify(out, target_level="Hard", bands=BANDS, require_medium_usage=False, score_mode="strict", initial_clue_count=30)
    assert ok is True

def test_require_jellyfish_expert_gate_blocks_when_missing():
    _cfg.REQUIRE_JELLYFISH_EXPERT = True
    out = DummyOutcome(techs=["Swordfish", "X-Wing"])
    ok, reason = verify(out, target_level="Expert", bands=BANDS, require_medium_usage=False, score_mode="strict", initial_clue_count=28)
    assert ok is False and "jellyfish_required" in reason

def test_require_jellyfish_expert_gate_allows_when_present():
    _cfg.REQUIRE_JELLYFISH_EXPERT = True
    out = DummyOutcome(techs=["Jellyfish", "Swordfish"])
    ok, reason = verify(out, target_level="Expert", bands=BANDS, require_medium_usage=False, score_mode="strict", initial_clue_count=28)
    assert ok is True