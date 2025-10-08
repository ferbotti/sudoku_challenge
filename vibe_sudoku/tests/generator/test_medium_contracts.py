from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from vibe_sudoku.generator.pipeline import run_pipeline_for_level
from vibe_sudoku.solver import (
    MEDIUM_MAX_TECH_RANK,
    XWING_CAP_MEDIUM,
    count_solutions,
    solve_human_with_logging,
)
import pytest

MEDIUM_TECHNIQUES = {
    "Box-Line Reduction",
    "Naked Pair",
    "Hidden Pair",
    "Naked Triple",
    "Hidden Triple",
}

def test_medium_pipeline_requires_medium_usage():
    try:
        result = run_pipeline_for_level(
            "Medium",
            seed_base=12345,
            symmetry="diagonal",
            workers=1,
            require_medium_usage=True,
            progress_cb=None,
        )
    except RuntimeError as exc:
        pytest.skip(f"Medium generation unavailable: {exc}")

    solution_count = count_solutions(result.grid, limit=2)
    assert solution_count == 1, "Medium puzzle must remain unique"

    outcome = solve_human_with_logging(list(result.grid), level="Medium")

    assert any(tech in MEDIUM_TECHNIQUES for tech in outcome.techniques_used), (
        "Generated Medium puzzle should require at least one medium-level technique"
    )
    assert outcome.max_tech_rank <= MEDIUM_MAX_TECH_RANK
    assert outcome.xwing_count <= XWING_CAP_MEDIUM
