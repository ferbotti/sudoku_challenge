# vibe_sudoku/io/writer.py
# Rich writer for Sudoku challenges: human-readable .txt + GUI-friendly .jsonl sidecar
from __future__ import annotations

from typing import Any, Dict, List, Optional
import json
import time

__all__ = ["save_challenge"]

# -----------------------------
# Helpers
# -----------------------------

def _solve_backtracking(puz: List[int]) -> Optional[List[int]]:
    """Return a solved grid or None (simple MRV backtracking; assumes valid/unique puzzles)."""
    grid = list(puz)
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]
    for i, v in enumerate(grid):
        if v:
            r, c = divmod(i, 9)
            b = (r // 3) * 3 + (c // 3)
            if v in rows[r] or v in cols[c] or v in boxes[b]:
                return None
            rows[r].add(v); cols[c].add(v); boxes[b].add(v)

    def cand(i: int) -> List[int]:
        if grid[i] != 0:
            return []
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + (c // 3)
        return [d for d in range(1, 10) if d not in rows[r] and d not in cols[c] and d not in boxes[b]]

    empties = [i for i, v in enumerate(grid) if v == 0]
    # Sort once by current candidate count; fine for our scope
    empties.sort(key=lambda i: len(cand(i)))

    def dfs(k: int) -> bool:
        if k == len(empties):
            return True
        i = empties[k]
        r, c = divmod(i, 9)
        b = (r // 3) * 3 + (c // 3)
        opts = cand(i)
        if not opts:
            return False
        for d in opts:
            grid[i] = d
            rows[r].add(d); cols[c].add(d); boxes[b].add(d)
            if dfs(k + 1):
                return True
            rows[r].remove(d); cols[c].remove(d); boxes[b].remove(d)
            grid[i] = 0
        return False

    ok = dfs(0)
    return grid if ok else None

def _count_clues(p: List[int]) -> int:
    return sum(1 for v in p if v)

def _grid_lines(g: List[int]) -> List[str]:
    return ["".join(str(x) for x in g[r * 9 : (r + 1) * 9]) for r in range(9)]

# -----------------------------
# Public writer
# -----------------------------

def save_challenge(outfile: str, accepted: List[Dict[str, Any]]) -> None:
    """
    Write a human-readable .txt and, alongside it, a machine-friendly .jsonl
    with one JSON object per puzzle. The payload includes all metadata needed
    for a GUI to render and validate the challenge.
    """
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    version = "SUDOKU_CHALLENGE_v1"

    # Sidecar JSONL
    jsonl_path = outfile.rsplit(".", 1)[0] + ".jsonl"
    jsonl_lines: List[str] = []

    with open(outfile, "w", encoding="utf-8") as f:
        f.write(f"# {version}\n")
        f.write(f"# generated_at: {timestamp}\n")
        f.write(f"# items: {len(accepted)}\n")

        for item in accepted:
            level = item.get("level")
            grid: List[int] = list(item.get("grid") or [])
            outcome = item.get("outcome")
            attempts = int(item.get("attempts", 0))
            elapsed = int(item.get("elapsed_ms", 0))
            reject_stats = dict(item.get("reject_stats", {}))
            accept_reason = item.get("accept_reason", "ok")
            seed = item.get("seed")
            symmetry = item.get("symmetry")

            # Solve (use outcome if available, else backtracking)
            solution: Optional[List[int]] = None
            if outcome is not None and getattr(outcome, "solved", False):
                solution = list(getattr(outcome, "grid", None) or [])
            if not solution:
                solution = _solve_backtracking(grid) or [0] * 81

            # Techniques
            techs = list(getattr(outcome, "techniques_used", []) or [])
            tcount: Dict[str, int] = {}
            for t in techs:
                tcount[t] = tcount.get(t, 0) + 1

            # Build ID
            _id = f"{seed if seed is not None else 0}-{level}-{symmetry if symmetry else 'random'}"

            # Header (human-friendly)
            f.write("\n=== PUZZLE START ===\n")
            f.write(f"ID: {_id}\n")
            f.write(f"LEVEL: {level}\n")
            f.write(f"SEED: {seed}\n")
            f.write(f"SYMMETRY: {symmetry}\n")
            f.write(f"ACCEPT: {accept_reason}\n")
            f.write(f"ATTEMPTS: {attempts}\n")
            f.write(f"TIME_MS: {elapsed}\n")
            f.write(f"CLUES: {_count_clues(grid)}\n")
            if outcome is not None:
                f.write(f"STEPS: {getattr(outcome, 'steps', 0)}\n")
                f.write(f"SCORE: {getattr(outcome, 'score', None)}\n")
                f.write(f"RANK_MAX: {getattr(outcome, 'max_tech_rank', None)}\n")
                f.write(f"XWING: {getattr(outcome, 'xwing_count', None)}\n")

            # Grids
            f.write("GRID:\n")
            for line in _grid_lines(grid):
                f.write(line + "\n")
            f.write("SOLUTION:\n")
            for line in _grid_lines(solution):
                f.write(line + "\n")

            # JSON payload
            given_positions = [i for i, v in enumerate(grid) if v != 0]
            payload: Dict[str, Any] = {
                "version": version,
                "generated_at": timestamp,
                "id": _id,
                "level": level,
                "seed": seed,
                "symmetry": symmetry,
                "accept": accept_reason,
                "attempts": attempts,
                "elapsed_ms": elapsed,
                "unique": True,  # pipeline enforces uniqueness
                "clues": _count_clues(grid),
                "given_positions": given_positions,
                "score": getattr(outcome, "score", None),
                "rank_max": getattr(outcome, "max_tech_rank", None),
                "xwing": getattr(outcome, "xwing_count", None),
                "score_mode": ("hybrid" if accept_reason == "ok_by_clueband" else "strict"),
                "reject_stats": reject_stats,
                "technique_counts": tcount,
                "techniques_used": techs,
                "grid": grid,
                "solution": solution,
                "log_steps": getattr(outcome, "steps", 0),
                "log": [
                    {
                        "technique": getattr(step, "technique", ""),
                        "placements": getattr(step, "placements", []),
                        "eliminations": getattr(step, "eliminations", []),
                    }
                    for step in (getattr(outcome, "log", []) or [])
                ],
            }

            f.write("JSON_START\n")
            f.write(json.dumps(payload, ensure_ascii=False) + "\n")
            f.write("JSON_END\n")
            f.write("=== PUZZLE END ===\n")

            jsonl_lines.append(json.dumps(payload, ensure_ascii=False))

    # Write sidecar JSONL
    with open(jsonl_path, "w", encoding="utf-8") as jf:
        jf.write("\n".join(jsonl_lines))
