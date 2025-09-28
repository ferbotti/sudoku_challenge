"""
vibe_sudoku.solver
==================

Unified exports for solver utilities, constants, dataclasses, and helpers.

This package exposes a single source of truth for Medium-level gating constants,
human-style solving with logging, preview bursts, acceptance verification, and
an exact-cover solution counter with early stop.

Typical imports:
    from vibe_sudoku.solver import (
        MEDIUM_MAX_TECH_RANK, MEDIUM_MIN_SINGLES_FIRST5, XWING_CAP_MEDIUM,
        MEDIUM_TECHNIQUES,
        SolveStep, SolveOutcome,
        has_quick_progress, preview_progress, run_preview_burst,
        solve_human_with_logging, verify_techniques_and_score,
        count_solutions,
    )
"""

from .solver import (
    # constants
    MEDIUM_MAX_TECH_RANK,
    MEDIUM_MIN_SINGLES_FIRST5,
    XWING_CAP_MEDIUM,
    MEDIUM_TECHNIQUES,
    # dataclasses
    SolveStep,
    SolveOutcome,
    # preview helpers
    has_quick_progress,
    preview_progress,
    run_preview_burst,
    # solver & gates
    solve_human_with_logging,
    verify_techniques_and_score,
    # exact cover counter
    count_solutions,
)

__all__ = [
    # constants
    "MEDIUM_MAX_TECH_RANK",
    "MEDIUM_MIN_SINGLES_FIRST5",
    "XWING_CAP_MEDIUM",
    "MEDIUM_TECHNIQUES",
    # dataclasses
    "SolveStep",
    "SolveOutcome",
    # helpers
    "has_quick_progress",
    "preview_progress",
    "run_preview_burst",
    # solver & verification
    "solve_human_with_logging",
    "verify_techniques_and_score",
    # exact cover
    "count_solutions",
]
