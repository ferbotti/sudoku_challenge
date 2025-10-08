
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

try:
    from vibe_sudoku.cli.export import outcome_to_jsonable, build_markdown_summary
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.cli.export import outcome_to_jsonable, build_markdown_summary

class DummyOutcome:
    def __init__(self):
        self.solved = True
        self.steps = 42
        self.score = 123
        self.max_tech_rank = 5
        self.xwing_count = 2
        self.techniques_used = ["X-Wing", "Swordfish", "Swordfish"]
        self.log = [{"step": 1, "technique": "Naked Single"}, {"step": 2, "technique": "X-Wing"}]

def test_outcome_serialization_basic():
    out = DummyOutcome()
    d = outcome_to_jsonable(out)
    assert d["steps"] == 42
    assert d["score"] == 123
    assert d["max_tech_rank"] == 5
    assert d["techniques_used"] == ["X-Wing", "Swordfish", "Swordfish"]
    assert isinstance(d["steps_log"], list) and len(d["steps_log"]) == 2

def test_build_markdown_summary_has_core_fields(tmp_path: Path):
    accepted = [{
        "level": "Hard",
        "grid": [0]*81,
        "outcome": DummyOutcome(),
        "seed": 123,
        "symmetry": "random",
    }]
    content = build_markdown_summary(accepted)
    assert "## Hard" in content
    assert "Steps:" in content and "Score:" in content
    assert "Techniques used" in content
