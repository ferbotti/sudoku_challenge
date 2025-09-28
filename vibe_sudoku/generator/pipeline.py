# vibe_sudoku/generator/pipeline.py
# Orchestrates Sudoku generation per difficulty level with acceptance gates.
# Adjusted to import constants/functions from vibe_sudoku.solver (single source of truth),
# raise Medium solver budget to 60 steps, and enforce "usage" gate for Medium via
# verify_techniques_and_score(require_medium_usage=True).
#
# This module is designed to cooperate with `vibe_sudoku/generator/remover.py`,
# which should provide `generate_candidate_puzzle(...)`. We call it defensively
# to tolerate signature differences across revisions.
from __future__ import annotations

import time
import importlib
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Any, List, Tuple

from vibe_sudoku.solver import (
    # single source of truth
    MEDIUM_MAX_TECH_RANK,
    MEDIUM_MIN_SINGLES_FIRST5,
    XWING_CAP_MEDIUM,
    MEDIUM_TECHNIQUES,
    # solver & gates
    count_solutions,
    solve_human_with_logging,
    run_preview_burst,
    verify_techniques_and_score,
)

# ======================
# Budgets and defaults
# ======================

SOLVER_STEP_BUDGET: Dict[str, int] = {
    "Easy": 320,
    "Medium": 60,     # raised from 40 -> 60
    "Hard": 1200,
    "Expert": 1800,
}

ScoreBands = {
    "Easy":   (0,   120),
    "Medium": (121, 300),
    "Hard":   (301, 800),
    "Expert": (801, 999999),
}

# ======================
# Data structures
# ======================

@dataclass
class CandidateResult:
    grid: List[int]
    unique: bool
    outcome: Optional[Any] = None   # SolveOutcome
    reason: str = "unknown"
    elapsed_ms: int = 0

@dataclass
class LevelResult:
    accepted: bool
    grid: Optional[List[int]] = None
    solution_outcome: Optional[Any] = None  # SolveOutcome
    attempts: int = 0
    elapsed_ms: int = 0
    reject_stats: Dict[str, int] = field(default_factory=dict)
    accept_reason: str = ""
    seed: Optional[int] = None
    symmetry: Optional[str] = None

# ======================
# Utilities
# ======================

def _call_generate_candidate_puzzle(
    seed: int,
    symmetry: str,
    target_level: str,
    **hints,
) -> List[int]:
    """
    Call into remover.generate_candidate_puzzle with defensive signature matching.
    """
    mod = importlib.import_module("vibe_sudoku.generator.remover")
    fn = getattr(mod, "generate_candidate_puzzle", None) or getattr(mod, "generate_candidate", None)
    if fn is None:
        raise RuntimeError("remover.generate_candidate_puzzle not found")
    try:
        return fn(seed=seed, symmetry=symmetry, target_level=target_level, **hints)
    except TypeError:
        # Retry with fewer parameters for older signatures
        try:
            return fn(seed=seed, symmetry=symmetry, target_level=target_level)
        except TypeError:
            return fn(seed, symmetry, target_level)

def _now_ms() -> int:
    return int(time.perf_counter_ns() / 1e6)

def _inc(stats: Dict[str, int], key: str) -> None:
    stats[key] = stats.get(key, 0) + 1

# ======================
# Core pipeline
# ======================

def run_pipeline_for_level(
    target_level: str,
    seed: int,
    symmetry: str = "random",
    max_attempts: int = 500,
    max_wall_ms: int = 60_000,
    require_medium_usage: bool = True,
    score_mode: str = "strict",
    progress_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> LevelResult:
    """
    Attempt to generate and accept a puzzle for the target level.
    Acceptance gates:
      1) Unique solution (count_solutions limit=2 == 1)
      2) verify_techniques_and_score(...) consistent with bands and caps
      3) For Medium (by default): at least one Medium technique WAS USED
    """
    start = _now_ms()
    reject_stats: Dict[str,int] = {}
    attempts = 0

    while attempts < max_attempts and (_now_ms() - start) < max_wall_ms:
        attempts += 1
        cand_start = _now_ms()
        # Hints to remover: allow it to be smarter for Medium if it supports it
        hints = {}
        if target_level == "Medium":
            hints.update(dict(require_medium_usage=require_medium_usage))

        try:
            grid = _call_generate_candidate_puzzle(seed=seed + attempts, symmetry=symmetry, target_level=target_level, **hints)
        except Exception as e:
            _inc(reject_stats, f"remover_error:{type(e).__name__}")
            continue

        # 1) Unique solution
        try:
            nsol = count_solutions(grid, limit=2)
        except Exception as e:
            _inc(reject_stats, f"counter_error:{type(e).__name__}")
            continue

        if nsol != 1:
            _inc(reject_stats, "non_unique_or_unsolvable")
            continue

        # 2) Solve with human solver under budget
        step_cap = SOLVER_STEP_BUDGET.get(target_level, 600)
        try:
            outcome = solve_human_with_logging(grid, step_cap=step_cap, time_budget_ms=None)
            # Ensure derived metrics are populated
            outcome.recompute_metrics()
        except Exception as e:
            _inc(reject_stats, f"solver_error:{type(e).__name__}")
            continue

        # 3) Verify difficulty + (optionally) Medium usage
        initial_clues = sum(1 for v in grid if v)
        ok, reason = verify_techniques_and_score(
            outcome,
            target_level=target_level,
            bands=ScoreBands,
            require_medium_usage=(require_medium_usage if target_level == "Medium" else False),
            score_mode=score_mode,
            initial_clue_count=initial_clues,
        )
        if not ok:
            # Second-chance: if only the score is out of band, try hybrid acceptance by clue band.
            if reason.startswith("score_out_of_band"):
                ok2, reason2 = verify_techniques_and_score(
                    outcome,
                    target_level=target_level,
                    bands=ScoreBands,
                    require_medium_usage=(require_medium_usage if target_level == "Medium" else False),
                    score_mode="hybrid",
                    initial_clue_count=initial_clues,
                )
                if ok2:
                    reason = reason2  # ok_by_clueband
                    # Accepted by hybrid path
                    return LevelResult(
                        accepted=True,
                        grid=list(grid),
                        solution_outcome=outcome,
                        attempts=attempts,
                        elapsed_ms=_now_ms() - start,
                        reject_stats=reject_stats,
                        accept_reason=reason2,
                        seed=seed,
                        symmetry=symmetry,
                    )
            _inc(reject_stats, reason)
            # Optional: soft telemetry on Medium usage mismatch
            if target_level == "Medium" and "missing_medium_feature" in reason:
                # quick burst to inspect early signals (purely diagnostic)
                try:
                    burst = run_preview_burst(grid, target_level, step_cap=20, scans_per_layer=3, time_budget_ms=300)
                    used_medium_preview = any(t in MEDIUM_TECHNIQUES for t in (burst.techniques_used or []))
                    if used_medium_preview:
                        _inc(reject_stats, "preview_used_medium_but_final_not")
                except Exception:
                    pass
            continue

        # Accepted!
        return LevelResult(
            accepted=True,
            grid=list(grid),
            solution_outcome=outcome,
            attempts=attempts,
            elapsed_ms=_now_ms() - start,
            reject_stats=reject_stats,
            accept_reason=reason,
            seed=seed,
            symmetry=symmetry,
        )

        # progress snapshots
        if progress_cb and attempts % 25 == 0:
            progress_cb({
                "level": target_level,
                "attempts": attempts,
                "elapsed_ms": _now_ms() - start,
                "reject_stats": dict(sorted(reject_stats.items(), key=lambda kv: (-kv[1], kv[0]))),
            })

    # If loop ends without acceptance
    return LevelResult(
        accepted=False,
        grid=None,
        solution_outcome=None,
        attempts=attempts,
        elapsed_ms=_now_ms() - start,
        reject_stats=reject_stats,
    )
