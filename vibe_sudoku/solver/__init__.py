
# vibe_sudoku/solver/__init__.py
from .search import count_solutions, solve_single_solution  # DLX-based exact cover
from .solver import (
    MEDIUM_MAX_TECH_RANK,
    MEDIUM_MIN_SINGLES_FIRST5,
    XWING_CAP_MEDIUM,
    HARD_SWORDFISH_CAP,
    SWORDFISH_BUDGET_MS,
    JELLYFISH_BUDGET_MS,
    FALLBACK_CLUE_GATES,
    MEDIUM_TECHNIQUES,
    SolveOutcome,
    verify_techniques_and_score,
    solve_human_with_logging,
    run_preview_burst,
)

__all__ = [
    "MEDIUM_MAX_TECH_RANK",
    "MEDIUM_MIN_SINGLES_FIRST5",
    "XWING_CAP_MEDIUM",
    "HARD_SWORDFISH_CAP",
    "SWORDFISH_BUDGET_MS",
    "JELLYFISH_BUDGET_MS",
    "FALLBACK_CLUE_GATES",
    "MEDIUM_TECHNIQUES",
    "SolveOutcome",
    "verify_techniques_and_score",
    "count_solutions",
    "solve_human_with_logging",
    "run_preview_burst",
]
