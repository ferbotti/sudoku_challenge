from __future__ import annotations

import time
import importlib
from dataclasses import dataclass, field
from typing import Callable, Dict, Optional, Any, List, Tuple

from vibe_sudoku.solver import (


    solve_single_solution,
    MEDIUM_MAX_TECH_RANK,
    MEDIUM_MIN_SINGLES_FIRST5,
    XWING_CAP_MEDIUM,
    MEDIUM_TECHNIQUES,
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
    "Easy":   (10,  400),
    "Medium": (400, 900),
    "Hard":   (700, 1600),
    "Expert": (1200, 3200),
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
    solution: Optional[List[int]] = None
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
) -> Any:
    """Call into remover.generate_candidate_puzzle defensively.
    May return a grid list or a dict {'grid': ..., 'solution': ...}.
    """
    mod = importlib.import_module("vibe_sudoku.generator.remover")
    fn = getattr(mod, "generate_candidate_puzzle", None) or getattr(mod, "generate_candidate", None)
    if fn is None:
        raise RuntimeError("remover.generate_candidate_puzzle not found")
    try:
        return fn(seed=seed, symmetry=symmetry, target_level=target_level, **hints)
    except TypeError:
        try:
            return fn(seed=seed, symmetry=symmetry, target_level=target_level)
        except TypeError:
            return fn(seed, symmetry, target_level)

def _now_ms() -> int:
    return int(time.perf_counter_ns() / 1e6)

def _inc(stats: Dict[str, int], key: str) -> None:
    stats[key] = stats.get(key, 0) + 1

def _compute_score_v2(outcome: Any, target_level: str) -> int:
    """Score v2 = soma de pesos por técnica + bônus de cadeia (cap). Baseline se sem passos/log."""
    W = {
        "Naked Single": 2, "Hidden Single": 2, "Box-Line Reduction": 3,
        "Naked Pair": 4, "Hidden Pair": 6, "Naked Triple": 6, "Hidden Triple": 7,
        "X-Wing": 12, "Finned X-Wing": 16, "Swordfish": 20, "Finned Swordfish": 24,
        "Jellyfish": 28, "Finned Jellyfish": 32, "W-Wing": 10, "Skyscraper": 10,
        "Two-String Kite": 10, "XY-Wing": 8, "X-Chain": 10, "XY-Chain": 12,
        "ALS-X": 16, "BUG+1": 12, "Unique Rectangle": 12, "UR": 12,
    }
    techs = getattr(outcome, "techniques_used", []) or []
    s = 0
    for t in techs:
        s += W.get((t or "").strip(), 0)
    total_chain = 0
    for entry in (getattr(outcome, "log", None) or []):
        ch = entry.get("chain")
        if isinstance(ch, list):
            total_chain += max(len(ch) - 2, 0)
            if total_chain > 60:
                total_chain = 60
                break
    s += total_chain
    if not getattr(outcome, "log", None) and getattr(outcome, "steps", 0) == 0:
        base = {"Easy": 16, "Medium": 32, "Hard": 64, "Expert": 110}.get((target_level or "Medium"), 32)
        s = max(s, base)
    return int(s)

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
    """Attempt to generate and accept a puzzle for the target level."""
    start = _now_ms()
    reject_stats: Dict[str,int] = {}
    attempts = 0

    while attempts < max_attempts and (_now_ms() - start) < max_wall_ms:
        attempts += 1
        hints: Dict[str, Any] = {}
        if target_level == "Medium":
            hints.update(dict(require_medium_usage=require_medium_usage))

        # Candidate
        try:
            res_obj = _call_generate_candidate_puzzle(
                seed=seed + attempts,
                symmetry=symmetry,
                target_level=target_level,
                **hints,
            )
            if isinstance(res_obj, dict):
                grid = res_obj.get("grid")
                _solution = res_obj.get("solution")
            else:
                grid = res_obj
                _solution = None

        # Ensure we have a concrete solution for export/logging
            if _solution is None:
                try:
                    _solution = solve_single_solution(grid)
                except Exception as e:
                    _inc(reject_stats, f"solver_error:{type(e).__name__}")
                    continue
        except Exception as e:
            _inc(reject_stats, f"remover_error:{type(e).__name__}")
            continue

        # Sanity
        if not isinstance(grid, list) or len(grid) != 81:
            _inc(reject_stats, "invalid_grid")
            continue
        if sum(1 for v in grid if v) >= 81:
            _inc(reject_stats, "grid_full[81_clues]")
            continue

        # 1) Unique
        try:
            nsol = count_solutions(grid, limit=2)
        except Exception as e:
            _inc(reject_stats, f"counter_error:{type(e).__name__}")
            continue
        if nsol != 1:
            _inc(reject_stats, "non_unique_or_unsolvable")
            continue

        # 2) Human solver
        step_cap = SOLVER_STEP_BUDGET.get(target_level, 600)
        try:
            outcome = solve_human_with_logging(grid, level=target_level, step_cap=step_cap, time_budget_ms=None)
            outcome.recompute_metrics()
        except Exception as e:
            _inc(reject_stats, f"solver_error:{type(e).__name__}")
            continue

        # 2b) Score v2 + anti T&E
        try:
            outcome.score = _compute_score_v2(outcome, target_level)
        except Exception:
            pass
        try:
            for _e in (getattr(outcome, "log", None) or []):
                tech = str(_e.get("technique", "")).lower()
                if _e.get("backtracks", 0) or "guess" in tech or "t&e" in tech:
                    _inc(reject_stats, "backtracks_nonzero")
                    raise RuntimeError("backtracks nonzero")
        except RuntimeError:
            continue

        # 3) Verify difficulty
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
                    return LevelResult(
                        accepted=True,
                        solution=_solution,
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
            if target_level == "Medium" and "missing_medium_feature" in reason:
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
            solution=_solution,
            grid=list(grid),
            solution_outcome=outcome,
            attempts=attempts,
            elapsed_ms=_now_ms() - start,
            reject_stats=reject_stats,
            accept_reason=reason,
            seed=seed,
            symmetry=symmetry,
        )

        # (optional) progress callback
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
