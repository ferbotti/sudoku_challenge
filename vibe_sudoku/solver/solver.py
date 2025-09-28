# vibe_sudoku/solver/solver.py
# Corrected, consolidated solver utilities and acceptance gates.
# Focus: single source of truth for Medium-level constants, preview bursts,
#        technique gating, solution counting with early stop, and structured logging.
#
# This module is intentionally self-contained for the counting solver and
# provides adaptable hooks to an existing human-style solver (techniques registry).
# If a project-specific human solver exists, we call it; otherwise we fallback
# to a minimal singles-only engine to keep the interface working.
#
# Public API (imported by generator/pipeline.py and others):
#   - MEDIUM_MAX_TECH_RANK, MEDIUM_MIN_SINGLES_FIRST5, XWING_CAP_MEDIUM
#   - MEDIUM_TECHNIQUES (set of technique names considered "Medium")
#   - SolveOutcome (dataclass)
#   - has_quick_progress(grid, min_singles=..., step_cap=...)
#   - preview_progress(grid, step_cap=...)
#   - run_preview_burst(grid, target_level, step_cap=..., scans_per_layer=..., time_budget_ms=...)
#   - solve_human_with_logging(grid, step_cap=..., time_budget_ms=...)
#   - verify_techniques_and_score(outcome, target_level, score_bands=...)
#   - count_solutions(grid, limit=2)
#
# Notes:
# - "grid" may be a flat 81-length iterable of ints/str or a 9x9 matrix; zeros/'.' mean empty.
# - This file defines acceptance fences aligned with the Medium-level corrections discussed:
#     * Medium "usage" gate (preview and final) should be enforced in the generator/pipeline,
#       but this module exposes MEDIUM_TECHNIQUES and helpers to check.
#     * Centralizes Medium constants to avoid drift.
# - Technique naming: we expose a normalized set; if your human solver uses other labels,
#   add aliases in TECH_ALIASES below to map them.
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Iterable, Dict, Set
import time as _time
import math
import random

# ======================
# Centralized constants
# ======================

# Up to "Hidden Triple" is considered Medium (rank 3). X-Wing is rank 4 and capped.
MEDIUM_MAX_TECH_RANK: int = 3
MEDIUM_MIN_SINGLES_FIRST5: int = 3  # soft gate to avoid over-penalizing Medium
XWING_CAP_MEDIUM: int = 1

# Techniques considered "Medium" for the usage gate.
MEDIUM_TECHNIQUES: Set[str] = {
    "Box-Line Reduction",
    "Locked Candidates",        # alias for Box-Line
    "Naked Pair", "Hidden Pair",
    "Naked Triple", "Hidden Triple",
}

# Technique aliases -> normalized names
TECH_ALIASES: Dict[str, str] = {
    "Locked Candidates": "Box-Line Reduction",
    "Locked Candidates (Type 1)": "Box-Line Reduction",
    "Locked Candidates (Type 2)": "Box-Line Reduction",
    "Pointing": "Box-Line Reduction",
    "Pointing Pair": "Box-Line Reduction",
    "Pointing Triple": "Box-Line Reduction",
    # singles
    "Single": "Naked Single",
    "Hidden Single (Row)": "Hidden Single",
    "Hidden Single (Col)": "Hidden Single",
    "Hidden Single (Box)": "Hidden Single",
}

# Technique ranks (lower = easier)
TECH_RANK: Dict[str, int] = {
    "Naked Single": 0,
    "Hidden Single": 0,
    "Naked Pair": 2,
    "Hidden Pair": 2,
    "Box-Line Reduction": 2,
    "Naked Triple": 3,
    "Hidden Triple": 3,
    "X-Wing": 4,
    # feel free to extend (Swordfish etc.) with higher ranks
}

# Default score weights per technique use (tunable)
TECH_SCORE: Dict[str, int] = {
    "Naked Single": 1,
    "Hidden Single": 2,
    "Naked Pair": 5,
    "Hidden Pair": 7,
    "Box-Line Reduction": 8,
    "Naked Triple": 10,
    "Hidden Triple": 12,
    "X-Wing": 20,
}

# Difficulty score bands (inclusive ranges). These can be tuned or overridden.
DEFAULT_SCORE_BANDS = {
    "Easy":   (0,   120),
    "Medium": (121, 300),
    "Hard":   (301, 800),
    "Expert": (801, 999999),
}

# Fallback gates when a full human-technique signal is not available
# Each tuple: (clue_min, clue_max, min_steps)
FALLBACK_CLUE_GATES = {
    "Medium": (28, 36, 25),
    "Hard":   (24, 30, 45),
    "Expert": (17, 26, 40),
}

# ==================================
# Data classes for logging outcomes
# ==================================

@dataclass
class SolveStep:
    technique: str
    details: str = ""
    placements: List[Tuple[int, int, int]] = field(default_factory=list)  # (r,c,val)
    eliminations: List[Tuple[int, int, int]] = field(default_factory=list)

@dataclass
class SolveOutcome:
    solved: bool
    steps: int
    grid: List[int]  # flat 81 ints (0=empty)
    techniques_used: List[str] = field(default_factory=list)
    log: List[SolveStep] = field(default_factory=list)
    max_tech_rank: int = 0
    xwing_count: int = 0
    score: int = 0
    elapsed_ms: int = 0

    def recompute_metrics(self) -> None:
        norm_names = [_normalize_tech_name(t) for t in self.techniques_used]
        self.max_tech_rank = max([TECH_RANK.get(t, 0) for t in norm_names] or [0])
        self.xwing_count = sum(1 for t in norm_names if t == "X-Wing")
        self.score = sum(TECH_SCORE.get(t, 0) for t in norm_names)

# =============================
# Utility: grid normalization
# =============================

def _flat81(grid: Iterable) -> List[int]:
    """Accepts 9x9 matrix or 81-seq; returns flat 81 list of ints (0..9)."""
    if isinstance(grid, (list, tuple)) and len(grid) == 9 and all(isinstance(r, (list, tuple)) for r in grid):
        data = [int(x) for row in grid for x in row]
    else:
        data = [int(str(x).replace('.', '0')) for x in grid]
    if len(data) != 81:
        raise ValueError("Grid must have 81 cells")
    return data

def _rc_to_box(r: int, c: int) -> int:
    return (r // 3) * 3 + (c // 3)

def _normalize_tech_name(name: str) -> str:
    return TECH_ALIASES.get(name, name)

# =====================================
# Human solver dispatch (pluggable)
# =====================================

def _try_external_human_solver(grid: List[int], step_cap: Optional[int], time_budget_ms: Optional[int]) -> Optional[SolveOutcome]:
    """
    Try to call a project-provided human solver if present. We attempt a few
    likely locations. If none is found, return None to trigger the fallback.
    """
    # Candidate imports (adjust to your project layout)
    candidates = [
        ("vibe_sudoku.solver.human", "solve_human_with_logging"),
        ("vibe_sudoku.solver.engine", "solve_human_with_logging"),
        ("vibe_sudoku.solver.techniques.registry", "solve_human_with_logging"),
        ("vibe_sudoku.solver.human_solver", "solve_human_with_logging"),
    ]
    for mod, fname in candidates:
        try:
            module = __import__(mod, fromlist=[fname])
            fn = getattr(module, fname, None)
            if fn is None:
                continue
            start = _time.perf_counter_ns()
            out = fn(grid=grid, step_cap=step_cap, time_budget_ms=time_budget_ms)
            # Expect out as SolveOutcome-like or a dict; adapt if needed.
            if isinstance(out, SolveOutcome):
                return out
            if isinstance(out, dict):
                so = SolveOutcome(
                    solved=out.get("solved", False),
                    steps=out.get("steps", 0),
                    grid=_flat81(out.get("grid", grid)),
                    techniques_used=[_normalize_tech_name(t) for t in out.get("techniques_used", [])],
                    log=out.get("log", []),
                    max_tech_rank=out.get("max_tech_rank", 0),
                    xwing_count=out.get("xwing_count", 0),
                    score=out.get("score", 0),
                    elapsed_ms=out.get("elapsed_ms", int((_time.perf_counter_ns() - start) / 1e6)),
                )
                if so.score == 0 or so.max_tech_rank == 0:
                    so.recompute_metrics()
                return so
        except Exception:
            # Silently ignore; fallback engine will take over
            continue
    return None

# =========================================
# Minimal fallback human-style solver (NS/HS)
# =========================================

def _candidates(grid: List[int]) -> List[Set[int]]:
    """Compute candidate sets for each cell (1..9); zeros for filled cells."""
    cand = [set(range(1, 10)) for _ in range(81)]
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]
    for idx, v in enumerate(grid):
        if v:
            r, c = divmod(idx, 9)
            rows[r].add(v); cols[c].add(v); boxes[_rc_to_box(r, c)].add(v)
            cand[idx].clear()
    for idx in range(81):
        if grid[idx] == 0:
            r, c = divmod(idx, 9)
            cand[idx] -= rows[r] | cols[c] | boxes[_rc_to_box(r, c)]
    return cand

def _place(grid: List[int], idx: int, val: int) -> None:
    grid[idx] = val

def _hidden_single(grid: List[int], cand: List[Set[int]]) -> Optional[Tuple[int,int,str]]:
    """Return (idx, val, scope) if a hidden single exists in row/col/box."""
    # rows
    for r in range(9):
        need = {d for d in range(1,10) if d not in {grid[r*9+c] for c in range(9)}}
        for d in need:
            spots = [r*9+c for c in range(9) if grid[r*9+c]==0 and d in cand[r*9+c]]
            if len(spots) == 1:
                return (spots[0], d, "Row")
    # cols
    for c in range(9):
        need = {d for d in range(1,10) if d not in {grid[r*9+c] for r in range(9)}}
        for d in need:
            spots = [r*9+c for r in range(9) if grid[r*9+c]==0 and d in cand[r*9+c]]
            if len(spots) == 1:
                return (spots[0], d, "Col")
    # boxes
    for br in range(3):
        for bc in range(3):
            cells = [(br*3+i)*9 + (bc*3+j) for i in range(3) for j in range(3)]
            present = {grid[idx] for idx in cells if grid[idx]!=0}
            need = set(range(1,10)) - present
            for d in need:
                spots = [idx for idx in cells if grid[idx]==0 and d in cand[idx]]
                if len(spots) == 1:
                    return (spots[0], d, "Box")
    return None

def _solve_fallback_human(grid: List[int], step_cap: Optional[int], time_budget_ms: Optional[int]) -> SolveOutcome:
    """
    Very simple human-style solver (Naked Single + Hidden Single) with logging.
    Provides a baseline structure and metrics; not meant to solve hard puzzles.
    """
    g = list(grid)
    steps: List[SolveStep] = []
    techniques_used: List[str] = []
    t0 = _time.perf_counter_ns()

    def time_up() -> bool:
        if time_budget_ms is None:
            return False
        return ((_time.perf_counter_ns() - t0) / 1e6) >= time_budget_ms

    made = True
    applied_steps = 0
    while made and (step_cap is None or applied_steps < step_cap) and not time_up():
        made = False
        cand = _candidates(g)

        # Naked Singles
        singles = [(idx, next(iter(c))) for idx, c in enumerate(cand) if g[idx]==0 and len(c)==1]
        if singles:
            for idx, val in singles:
                _place(g, idx, val)
                steps.append(SolveStep(technique="Naked Single", placements=[(idx//9, idx%9, val)]))
                techniques_used.append("Naked Single")
                applied_steps += 1
                if step_cap is not None and applied_steps >= step_cap:
                    break
                if time_up():
                    break
            made = True
            continue

        # Hidden Singles
        hs = _hidden_single(g, cand)
        if hs:
            idx, val, scope = hs
            _place(g, idx, val)
            steps.append(SolveStep(technique=f"Hidden Single ({scope})", placements=[(idx//9, idx%9, val)]))
            techniques_used.append("Hidden Single")
            applied_steps += 1
            made = True
            continue

    solved = all(v != 0 for v in g)
    out = SolveOutcome(
        solved=solved,
        steps=applied_steps,
        grid=g,
        techniques_used=[_normalize_tech_name(t) for t in techniques_used],
        log=steps,
        elapsed_ms=int((_time.perf_counter_ns() - t0) / 1e6),
    )
    out.recompute_metrics()
    return out

# ====================================
# Public human solver with dispatch
# ====================================

def solve_human_with_logging(grid: Iterable, step_cap: Optional[int] = None, time_budget_ms: Optional[int] = None) -> SolveOutcome:
    g = _flat81(grid)
    # Try project-specific human solver first
    ext = _try_external_human_solver(g, step_cap, time_budget_ms)
    if ext is not None:
        # Normalize technique names and recompute derived metrics to be safe
        ext.techniques_used = [_normalize_tech_name(t) for t in (ext.techniques_used or [])]
        ext.recompute_metrics()
        return ext
    # Fallback
    return _solve_fallback_human(g, step_cap, time_budget_ms)

# ============================================
# Preview helpers (for generator pre-filtering)
# ============================================

def has_quick_progress(grid: Iterable, min_singles: int = 2, step_cap: int = 5, time_budget_ms: int = 100) -> bool:
    """True if the first few steps produce at least `min_singles` placements quickly."""
    out = solve_human_with_logging(grid, step_cap=step_cap, time_budget_ms=time_budget_ms)
    singles = sum(1 for t in out.techniques_used if t in ("Naked Single", "Hidden Single"))
    return singles >= min_singles

def preview_progress(grid: Iterable, step_cap: int = 12, time_budget_ms: int = 200) -> SolveOutcome:
    """Run a short attempt to gauge early techniques and difficulty signals."""
    return solve_human_with_logging(grid, step_cap=step_cap, time_budget_ms=time_budget_ms)

def run_preview_burst(
    grid: Iterable,
    target_level: str,
    step_cap: int = 20,
    scans_per_layer: int = 3,
    time_budget_ms: int = 300
) -> SolveOutcome:
    """
    Execute multiple short previews and aggregate the most informative outcome.
    We pick the preview with the highest max_tech_rank (but prefer ones that
    remain within the target caps) as a signal for gating.
    """
    best: Optional[SolveOutcome] = None
    for _ in range(max(1, scans_per_layer)):
        out = solve_human_with_logging(grid, step_cap=step_cap, time_budget_ms=time_budget_ms)
        if best is None:
            best = out
        else:
            # prefer higher rank; tie-break by score, then steps
            if (out.max_tech_rank, out.score, out.steps) > (best.max_tech_rank, best.score, best.steps):
                best = out
    return best if best is not None else preview_progress(grid, step_cap=step_cap, time_budget_ms=time_budget_ms)

# =====================================
# Acceptance gate and score verification
# =====================================

def _score_bands(bands: Optional[Dict[str, Tuple[int, int]]]) -> Dict[str, Tuple[int, int]]:
    return bands or DEFAULT_SCORE_BANDS

def verify_techniques_and_score(
    outcome: SolveOutcome,
    target_level: str,
    bands: Optional[Dict[str, Tuple[int, int]]] = None,
    require_medium_usage: bool = True,
    score_mode: str = "strict",  # 'strict' or 'hybrid'
    initial_clue_count: Optional[int] = None,
) -> Tuple[bool, str]:
    """
    Verify whether a SolveOutcome matches the target difficulty:
      - score within band
      - max technique rank within cap (and X-Wing cap for Medium)
      - for Medium: optionally require that at least one Medium technique WAS USED
    Returns (ok, reason_if_not_ok).
    """
    bands = _score_bands(bands)
    lo, hi = bands.get(target_level, (0, 10**9))
    score = outcome.score
    if not (lo <= score <= hi):
        if score_mode == "hybrid" and target_level in FALLBACK_CLUE_GATES:
            # Consider accepting by clue band if we lack medium/hard techniques
            clue_ok = False
            steps_ok = False
            clue_min, clue_max, min_steps = FALLBACK_CLUE_GATES[target_level]
            if initial_clue_count is not None:
                clue_ok = (clue_min <= initial_clue_count <= clue_max)
            steps_ok = (outcome.steps >= min_steps)
            # Basic cap guard: don't allow if rank clearly exceeds target caps
            rank_ok = True
            if target_level == "Medium" and outcome.max_tech_rank > MEDIUM_MAX_TECH_RANK:
                rank_ok = False
            if clue_ok and steps_ok and rank_ok:
                # downgrade reason is 'ok_by_clueband'
                return (True, "ok_by_clueband")
        return (False, f"score_out_of_band[{score} not in {lo}..{hi}]")

    # Rank caps
    if target_level == "Easy":
        if outcome.max_tech_rank > 1:  # allow up to pairs as a rare spill?
            return (False, f"rank_too_high[{outcome.max_tech_rank}]")
    elif target_level == "Medium":
        if outcome.max_tech_rank > MEDIUM_MAX_TECH_RANK:
            return (False, f"rank_too_high[{outcome.max_tech_rank}]")
        if outcome.xwing_count > XWING_CAP_MEDIUM:
            return (False, f"xwing_cap_exceeded[{outcome.xwing_count}>{XWING_CAP_MEDIUM}]")
        if require_medium_usage:
            used_medium = any(_normalize_tech_name(t) in MEDIUM_TECHNIQUES for t in outcome.techniques_used)
            if not used_medium:
                return (False, "missing_medium_feature[no_medium_technique_used]")
    elif target_level == "Hard":
        # allow higher ranks, but keep sanity checks if needed
        pass
    elif target_level == "Expert":
        pass

    # Hybrid fallback: if strict checks above failed earlier, we wouldn't be here.
    # But if score_mode=='hybrid' and we are under-scored while lacking higher-rank signals,
    # allow acceptance by clue-band + minimal step count. This block mainly serves callers that
    # invoke verify twice (strict first, then hybrid). Here we simply accept 'ok' as we passed caps.
    return (True, "ok")

# ==================================
# Exact-cover solution counter (DFS)
# ==================================

# Four constraints per cell: (r,c), (r,val), (c,val), (box,val) => 81*4 = 324 columns
# Each row in the cover matrix corresponds to placing a digit in a cell.


def count_solutions(grid: Iterable, limit: int = 2) -> int:
    """
    Count Sudoku solutions by recursive backtracking with forward-checking and MRV.
    Stops early when reaching `limit`. Returns the number of solutions found (0..limit).
    """
    G = _flat81(grid)
    # Precompute row/col/box sets
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]
    empties = []
    for idx, v in enumerate(G):
        r, c = divmod(idx, 9)
        if v:
            b = _rc_to_box(r, c)
            # if conflict in givens, no solution
            if v in rows[r] or v in cols[c] or v in boxes[b]:
                return 0
            rows[r].add(v); cols[c].add(v); boxes[b].add(v)
        else:
            empties.append(idx)

    # Pre-candidate lists
    cands = [set() for _ in range(81)]
    for idx in empties:
        r, c = divmod(idx, 9)
        b = _rc_to_box(r, c)
        cands[idx] = set(range(1,10)) - rows[r] - cols[c] - boxes[b]
        if not cands[idx]:
            return 0  # dead at start

    solutions = 0

    def choose_var():
        # Minimum Remaining Values (MRV)
        best_idx = None
        best_size = 10
        for idx in empties:
            if G[idx] == 0:
                s = len(cands[idx])
                if s < best_size:
                    best_size = s
                    best_idx = idx
                    if s <= 1:
                        break
        return best_idx

    def assign(idx, val, trail):
        r, c = divmod(idx, 9)
        b = _rc_to_box(r, c)
        G[idx] = val
        rows[r].add(val); cols[c].add(val); boxes[b].add(val)
        # forward checking: remove val from peers
        # track changes in 'trail' to undo later
        # row peers
        for cc in range(9):
            j = r*9 + cc
            if G[j] == 0 and val in cands[j]:
                cands[j].remove(val); trail.append(j)
                if not cands[j]:
                    return False
        # col peers
        for rr in range(9):
            j = rr*9 + c
            if G[j] == 0 and val in cands[j]:
                cands[j].remove(val); trail.append(j)
                if not cands[j]:
                    return False
        # box peers
        br, bc = 3*(r//3), 3*(c//3)
        for dr in range(3):
            for dc in range(3):
                rr, cc = br+dr, bc+dc
                j = rr*9 + cc
                if G[j] == 0 and val in cands[j]:
                    cands[j].remove(val); trail.append(j)
                    if not cands[j]:
                        return False
        return True

    def unassign(idx, val, trail):
        r, c = divmod(idx, 9)
        b = _rc_to_box(r, c)
        G[idx] = 0
        rows[r].remove(val); cols[c].remove(val); boxes[b].remove(val)
        # restore candidates
        # trail contains indices that had 'val' removed
        for j in trail:
            cands[j].add(val)

    def dfs():
        nonlocal solutions
        if solutions >= limit:
            return
        v = choose_var()
        if v is None:
            # all filled
            solutions += 1
            return
        # snapshot candidates for v to iterate smallest domain first
        options = sorted(cands[v])
        if not options:
            return
        # Save domain of v; when we assign, we don't need to maintain cands[v]
        # we'll recompute on backtrack implicitly because G[v]=0 resets candidate via rebuild? Here we'll restore by recomputing quickly.
        saved_cands_v = set(cands[v])

        for val in options:
            # Check consistency before assign
            r, c = divmod(v, 9)
            b = _rc_to_box(r, c)
            if (val in rows[r]) or (val in cols[c]) or (val in boxes[b]):
                continue
            # assign with forward checking
            trail = []
            ok = assign(v, val, trail)
            if ok:
                dfs()
            # backtrack
            unassign(v, val, trail)
            if solutions >= limit:
                break

        # restore cands[v]
        cands[v] = saved_cands_v

    dfs()
    return solutions

# =================
# Public exports
# =================

__all__ = [
    # constants
    "MEDIUM_MAX_TECH_RANK",
    "MEDIUM_MIN_SINGLES_FIRST5",
    "XWING_CAP_MEDIUM",
    "MEDIUM_TECHNIQUES",
    # classes
    "SolveStep",
    "SolveOutcome",
    # helpers
    "has_quick_progress",
    "preview_progress",
    "run_preview_burst",
    # solver & gates
    "solve_human_with_logging",
    "verify_techniques_and_score",
    # exact cover
    "count_solutions",
]
