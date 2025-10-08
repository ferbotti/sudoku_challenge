# vibe_sudoku/generator/remover.py
from __future__ import annotations
from typing import List, Optional, Tuple
import random

Index = int
Grid = List[int]

# ----------------------
# Configuration (clue bands by level)
# ----------------------
CLUE_BANDS = {
    "easy":   (34, 60),
    "medium": (28, 45),
    "hard":   (24, 35),
    "expert": (22, 33),
}

def _rc(i: int) -> Tuple[int, int]:
    return divmod(i, 9)

def _sym_partner(i: Index, symmetry: str) -> Index:
    r, c = _rc(i)
    sym = (symmetry or "random").lower()
    if sym == "mirror":
        r2, c2 = r, 8 - c
        return r2 * 9 + c2
    if sym == "central":
        r2, c2 = 8 - r, 8 - c
        return r2 * 9 + c2
    r2, c2 = 8 - r, 8 - c
    return r2 * 9 + c2

def _count_clues(g: Grid) -> int:
    return sum(1 for v in g if v)

def _clone(g: Grid) -> Grid:
    return list(g)

def _rng(seed: int) -> random.Random:
    return random.Random(seed & 0x7fffffff)

def count_solutions(grid: Grid, limit: int = 2) -> int:
    g = list(int(x) for x in grid)
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]
    empties: List[int] = []
    for i, v in enumerate(g):
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + (c // 3)
        if v:
            if v in rows[r] or v in cols[c] or v in boxes[b]:
                return 0
            rows[r].add(v); cols[c].add(v); boxes[b].add(v)
        else:
            empties.append(i)

    def candidates(i: int):
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + (c // 3)
        used = rows[r] | cols[c] | boxes[b]
        for d in range(1, 10):
            if d not in used:
                yield d

    sol_count = 0

    def dfs() -> bool:
        nonlocal sol_count
        if sol_count >= limit:
            return True
        if not empties:
            sol_count += 1
            return sol_count >= limit
        best_idx = -1
        best_cands = None
        best_len = 10
        for idx, i in enumerate(empties):
            cs = tuple(candidates(i))
            ln = len(cs)
            if ln < best_len:
                best_len = ln
                best_cands = cs
                best_idx = idx
                if ln <= 1:
                    break
        if best_len == 0:
            return False
        i = empties.pop(best_idx)
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + (c // 3)
        for d in best_cands:
            g[i] = d
            rows[r].add(d); cols[c].add(d); boxes[b].add(d)
            if dfs():
                if sol_count >= limit:
                    return True
            rows[r].remove(d); cols[c].remove(d); boxes[b].remove(d)
            g[i] = 0
        empties.insert(best_idx, i)
        return False

    dfs()
    return sol_count

def _unique(g: Grid) -> bool:
    try:
        return count_solutions(g, limit=2) == 1
    except Exception:
        return False

def _make_full_solution(seed: int) -> Grid:
    rng = _rng(seed)
    base = [[(r * 3 + r // 3 + c) % 9 for c in range(9)] for r in range(9)]
    rows = list(range(9))
    cols = list(range(9))
    digs = list(range(9))
    def _shuffle_groups(seq):
        groups = [seq[i:i+3] for i in range(0, 9, 3)]
        rng.shuffle(groups)
        return [x for g in groups for x in g]
    rows = _shuffle_groups(rows)
    cols = _shuffle_groups(cols)
    rng.shuffle(digs)
    g = [0]*81
    for r in range(9):
        br = base[rows[r]]
        for c in range(9):
            g[r*9+c] = digs[br[cols[c]]] + 1
    return g

def _target_clue_range(level: str) -> Tuple[int, int]:
    lvl = (level or "medium").lower()
    lo, hi = CLUE_BANDS.get(lvl, CLUE_BANDS["medium"])
    return lo, hi

def remove_clues(
    solved_grid: Grid,
    symmetry: str = "random",
    rng: Optional[random.Random] = None,
    target_level: str = "Medium",
    max_iters: int = 3000,
) -> Grid:
    rng = rng or _rng(sum(solved_grid) * 257)
    puzzle = _clone(solved_grid)
    lo, hi = _target_clue_range(target_level)

    order = list(range(81))
    rng.shuffle(order)

    iters = 0
    while iters < max_iters and _count_clues(puzzle) > lo and order:
        iters += 1
        i = order.pop()
        j = _sym_partner(i, symmetry)

        if puzzle[i] == 0:
            continue
        if i == j:
            saved = puzzle[i]
            puzzle[i] = 0
            if _count_clues(puzzle) >= lo and _unique(puzzle):
                continue
            puzzle[i] = saved
            continue

        if puzzle[j] == 0:
            continue

        vi, vj = puzzle[i], puzzle[j]
        puzzle[i] = puzzle[j] = 0
        if _count_clues(puzzle) >= lo and _unique(puzzle):
            continue
        puzzle[i], puzzle[j] = vi, vj

    greedy = [k for k in range(81) if puzzle[k] != 0]
    rng.shuffle(greedy)
    for k in greedy:
        if _count_clues(puzzle) <= lo:
            break
        saved = puzzle[k]
        puzzle[k] = 0
        if _count_clues(puzzle) >= lo and _unique(puzzle):
            continue
        puzzle[k] = saved

    if _count_clues(puzzle) >= 81:
        cells = list(range(81))
        rng.shuffle(cells)
        for i in cells:
            if puzzle[i] == 0:
                continue
            saved = puzzle[i]
            puzzle[i] = 0
            if _unique(puzzle):
                break
            puzzle[i] = saved

    return puzzle

def generate_candidate_puzzle(
    seed: int,
    symmetry: str = "random",
    target_level: str = "Medium",
    **hints,
) -> Grid:
    full = _make_full_solution(seed)
    puz = remove_clues(full, symmetry=symmetry, rng=_rng(seed), target_level=target_level)
    return puz
