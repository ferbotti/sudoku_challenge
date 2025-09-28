# vibe_sudoku/generator/remover.py
# Candidate puzzle generator with symmetry-based clue removal, uniqueness checks,
# and richer Medium heuristics:
#  - Uses single-source constants from vibe_sudoku.solver
#  - Soft progress gating (don't lock groups too early)
#  - Dynamic preview burst scaling by "feature-starved" streak
#  - Optional "require_medium_usage" at generation time (preview usage gate)
#
# NOTE: This module is self-sufficient but will try to reuse project-provided
# full-grid seeding logic if available (vibe_sudoku.generator.solution). If not
# present, it falls back to a simple backtracking seeder.
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple, Optional, Set, Dict
import random
import time
import importlib

from vibe_sudoku.solver import (
    MEDIUM_TECHNIQUES,
    count_solutions,
    run_preview_burst,
    solve_human_with_logging,
    verify_techniques_and_score,
)

# ======================
# Config
# ======================

DEFAULT_SYMMETRIES = ("rot90", "mirror", "central")
CLUE_TARGETS = {
    "Easy":   (36, 45),  # inclusive range of final clues
    "Medium": (28, 36),
    "Hard":   (24, 30),
    "Expert": (17, 26),
}

# ======================
# Utilities
# ======================

def _now_ms() -> int:
    return int(time.perf_counter_ns() / 1e6)

def _flat81(grid) -> List[int]:
    if isinstance(grid, (list, tuple)) and len(grid) == 9 and all(isinstance(r, (list, tuple)) for r in grid):
        data = [int(x) for row in grid for x in row]
    else:
        data = [int(str(x).replace('.', '0')) for x in grid]
    if len(data) != 81:
        raise ValueError("Grid must have 81 cells")
    return data

def _rc(idx: int) -> Tuple[int,int]:
    return divmod(idx, 9)

def _box(r: int, c: int) -> int:
    return (r//3)*3 + (c//3)

# ======================
# Full grid seeding
# ======================

def _seed_full_grid(seed: int) -> List[int]:
    """
    Try project-provided seeder first; fallback to a simple backtracking generator.
    """
    # Try external seeder(s)
    candidates = [
        ("vibe_sudoku.generator.solution", "seed_completed_grid"),
        ("vibe_sudoku.generator.solution", "generate_full_grid"),
        ("vibe_sudoku.generator.solution", "generate"),
        ("vibe_sudoku.generator.solution", "make_solution"),
    ]
    for mod, fname in candidates:
        try:
            m = importlib.import_module(mod)
            fn = getattr(m, fname, None)
            if fn:
                rnd = random.Random(seed)
                out = fn(rng=rnd) if "rng" in fn.__code__.co_varnames else fn(seed)
                return _flat81(out)
        except Exception:
            continue

    # Fallback: simple randomized backtracking
    rnd = random.Random(seed)
    grid = [0]*81
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]

    def place(idx: int) -> bool:
        if idx == 81:
            return True
        r, c = _rc(idx)
        b = _box(r, c)
        digits = list(range(1, 10))
        rnd.shuffle(digits)
        for d in digits:
            if d in rows[r] or d in cols[c] or d in boxes[b]:
                continue
            grid[idx] = d
            rows[r].add(d); cols[c].add(d); boxes[b].add(d)
            if place(idx+1):
                return True
            grid[idx] = 0
            rows[r].remove(d); cols[c].remove(d); boxes[b].remove(d)
        return False

    ok = place(0)
    if not ok:
        raise RuntimeError("Failed to seed a full grid (fallback)")
    return grid

# ======================
# Symmetry helpers
# ======================

def _sym_partner(idx: int, kind: str) -> int:
    r, c = _rc(idx)
    if kind == "rot90":   # 180-degree (central) is more common; "rot90" we'll use 180 actually for puzzle symmetry
        return (8-r)*9 + (8-c)  # central/180
    if kind == "central":
        return (8-r)*9 + (8-c)
    if kind == "mirror":  # vertical mirror
        return r*9 + (8-c)
    return idx  # none

def _build_groups(symmetry: str) -> List[Tuple[int, ...]]:
    groups = []
    used = set()
    for idx in range(81):
        if idx in used:
            continue
        if symmetry in ("rot90", "central", "mirror"):
            p = _sym_partner(idx, symmetry)
            if p == idx:
                groups.append((idx,))
                used.add(idx)
            else:
                g = tuple(sorted({idx, p}))
                for k in g: used.add(k)
                groups.append(g)
        else:
            groups.append((idx,))
            used.add(idx)
    return groups

# ======================
# Removal engine
# ======================

@dataclass
class RemovalState:
    puzzle: List[int]
    locked: Set[int]
    groups: List[Tuple[int, ...]]
    rnd: random.Random
    reject_stats: Dict[str, int]
    feature_starved_streak: int = 0
    removals_accepted: int = 0

def _inc(stats: Dict[str, int], key: str) -> None:
    stats[key] = stats.get(key, 0) + 1

def _count_clues(puz: List[int]) -> int:
    return sum(1 for v in puz if v)

def _dynamic_preview(puz: List[int], target_level: str, streak: int) -> Optional[object]:
    """
    Run a preview burst with budgets scaled by feature-starved streak (0..3).
    Returns SolveOutcome or None if preview errors.
    """
    try:
        k = min(max(streak // 5, 0), 3)  # 0..3, step every 5 starved rejections
        step_cap = 20 + 10*k
        scans = 3 + k         # up to 6
        budget = 300 + 100*k  # up to 600 ms
        return run_preview_burst(puz, target_level, step_cap=step_cap, scans_per_layer=scans, time_budget_ms=budget)
    except Exception:
        return None

def _attempt_group_removal(st: RemovalState, group: Tuple[int, ...], target_level: str, require_medium_usage: bool) -> bool:
    """
    Try removing the given group; keep it if uniqueness holds and the preview gates pass.
    Soft gating: if Medium usage is required but not seen in preview, we do NOT lock the group,
    just revert and increment starved streak.
    """
    saved = [(i, st.puzzle[i]) for i in group]
    # remove clues
    for i in group:
        st.puzzle[i] = 0

    # Uniqueness check
    nsol = count_solutions(st.puzzle, limit=2)
    if nsol != 1:
        # revert and lock
        for i, v in saved:
            st.puzzle[i] = v
        for i, _ in saved:
            st.locked.add(i)
        _inc(st.reject_stats, "non_unique")
        st.feature_starved_streak = 0  # reset on structural rejection
        return False

    # Optional Medium preview gate
    if target_level == "Medium" and require_medium_usage:
        burst = _dynamic_preview(st.puzzle, target_level, st.feature_starved_streak)
        if burst is None:
            # treat as soft rejection to avoid false negatives
            for i, v in saved:
                st.puzzle[i] = v
            _inc(st.reject_stats, "preview_error")
            st.feature_starved_streak += 1
            return False
        used_medium = any(t in MEDIUM_TECHNIQUES for t in (burst.techniques_used or []))
        if not used_medium:
            # soft reject: revert but do NOT lock; increase starved streak
            for i, v in saved:
                st.puzzle[i] = v
            _inc(st.reject_stats, "missing_medium_preview")
            st.feature_starved_streak += 1
            return False

    # Accept removal
    st.removals_accepted += 1
    st.feature_starved_streak = 0
    _inc(st.reject_stats, "accepted_removal")
    return True

def _choose_candidate_group(st: RemovalState) -> Optional[Tuple[int, ...]]:
    # prefer larger not-locked groups earlier; randomize order deterministically
    choices = []
    for g in st.groups:
        if any(i in st.locked for i in g):
            continue
        if all(st.puzzle[i] == 0 for i in g):
            continue
        choices.append(g)
    if not choices:
        return None
    st.rnd.shuffle(choices)
    return choices[0]

# ======================
# Public API
# ======================

def generate_candidate_puzzle(
    seed: int,
    symmetry: str = "random",
    target_level: str = "Medium",
    require_medium_usage: bool = True,
) -> List[int]:
    """
    Generate a candidate puzzle for the given target_level.
    Strategy:
      1) Seed a full valid Sudoku.
      2) Remove clues in symmetry groups while keeping uniqueness.
      3) For Medium (by default), require that preview uses at least one Medium technique.
      4) Stop when clue-count is within the target band; final check uses full solver gate.
    """
    rnd = random.Random(seed)
    sym = symmetry
    if sym == "random":
        sym = rnd.choice(DEFAULT_SYMMETRIES)

    full = _seed_full_grid(seed)
    puz = list(full)
    groups = _build_groups(sym)
    st = RemovalState(puzzle=puz, locked=set(), groups=groups, rnd=rnd, reject_stats={})

    lo, hi = CLUE_TARGETS.get(target_level, (24, 40))
    # Removal loop
    safety = 0
    while _count_clues(st.puzzle) > hi and safety < 2000:
        safety += 1
        g = _choose_candidate_group(st)
        if g is None:
            break
        _attempt_group_removal(st, g, target_level, require_medium_usage=require_medium_usage)

    # If still above hi, attempt extra removals without Medium gate (structure first)
    safety2 = 0
    while _count_clues(st.puzzle) > hi and safety2 < 500:
        safety2 += 1
        g = _choose_candidate_group(st)
        if g is None:
            break
        # Temporarily ignore medium usage to reach band; uniqueness only
        _attempt_group_removal(st, g, target_level, require_medium_usage=False)

    # If below lo, restore some clues deterministically
    while _count_clues(st.puzzle) < lo:
        # restore a random zero back to solution's digit (biased to maintain symmetry where possible)
        zeros = [i for i,v in enumerate(st.puzzle) if v == 0]
        if not zeros: break
        idx = rnd.choice(zeros)
        st.puzzle[idx] = full[idx]

    # Final acceptance check: unique and difficulty gates
    if count_solutions(st.puzzle, limit=2) != 1:
        # as a last resort, add back random clues until unique
        zeros = [i for i,v in enumerate(st.puzzle) if v == 0]
        rnd.shuffle(zeros)
        for i in zeros:
            st.puzzle[i] = full[i]
            if count_solutions(st.puzzle, limit=2) == 1:
                break

    # Run full human solver (the pipeline will also check)
    out = solve_human_with_logging(st.puzzle, step_cap=None, time_budget_ms=None)
    out.recompute_metrics()
    ok, reason = verify_techniques_and_score(out, target_level=target_level, bands=None, require_medium_usage=(require_medium_usage if target_level=="Medium" else False))
    if not ok:
        # This function returns a candidate; the pipeline decides final acceptance.
        # We leave the candidate as-is to let outer loop reject by reason.
        pass

    return st.puzzle
