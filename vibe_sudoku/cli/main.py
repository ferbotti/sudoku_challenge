# vibe_sudoku/cli/main.py
# CLI runner for Sudoku generation with resilient behavior:
#  - per-level try/except (no global abort)
#  - --best-effort to keep and write partial results
#  - --fallback-medium-presence to relax Medium "usage" gate (presence-only via pipeline flag)
#  - progress snapshots and failure summaries
from __future__ import annotations

import sys
import argparse
import time
from typing import Any, Dict, List, Optional

from vibe_sudoku.generator.pipeline import run_pipeline_for_level
from vibe_sudoku.solver import SolveOutcome

LEVELS = ["Easy", "Medium", "Hard", "Expert"]

def _now_ms() -> int:
    return int(time.perf_counter_ns() / 1e6)

def log_phase(msg: str, is_error: bool = False) -> None:
    prefix = "[ERROR]" if is_error else "[INFO] "
    ts = time.strftime("%H:%M:%S")
    stream = sys.stderr if is_error else sys.stdout
    print(f"{prefix} {ts} {msg}", file=stream, flush=True)

def _format_top_reasons(reject_stats: Dict[str,int], n: int = 5) -> str:
    items = sorted(reject_stats.items(), key=lambda kv: (-kv[1], kv[0]))[:n]
    return ", ".join(f"{k}:{v}" for k,v in items) if items else "(no rejects logged)"

def _try_write_with_project_io(outfile: str, accepted: List[Dict[str,Any]]) -> bool:
    """
    Try to use project-provided writer utilities if available; return True on success.
    """
    candidates = [
        ("vibe_sudoku.io.writer", "save_challenge"),
        ("vibe_sudoku.io", "save_challenge"),
        ("vibe_sudoku.io", "write_challenge"),
        ("vibe_sudoku.io.writer", "write_challenge_file"),
    ]
    for mod, fname in candidates:
        try:
            m = __import__(mod, fromlist=[fname])
            fn = getattr(m, fname, None)
            if fn is None:
                continue
            fn(outfile, accepted)  # assume signature (path, data)
            return True
        except Exception:
            continue
    return False

def _fallback_write(outfile: str, accepted: List[Dict[str,Any]]) -> None:
    """
    Minimal text writer: one block per accepted level with very simple metadata.
    """
    with open(outfile, "w", encoding="utf-8") as f:
        f.write("# sudoku_challenge.txt (fallback writer)\n")
        for item in accepted:
            lvl = item["level"]
            grid = item["grid"]
            out: Optional[SolveOutcome] = item.get("outcome")
            f.write("\n=== " + lvl + " ===\n")
            f.write("GRID:\n")
            # pretty print 9x9
            for r in range(9):
                row = grid[r*9:(r+1)*9]
                f.write("".join(str(x) for x in row) + "\n")
            if out is not None:
                f.write(f"STEPS:{out.steps} SCORE:{out.score} RANK_MAX:{out.max_tech_rank} XWING:{out.xwing_count}\n")
                techs = ", ".join(out.techniques_used)
                f.write(f"TECHS_USED:{techs}\n")

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Sudoku challenge generator")
    p.add_argument("--seed", type=int, default=12345, help="Base seed")
    p.add_argument("--symmetry", type=str, default="random", choices=["random","rot90","mirror","central"])
    p.add_argument("--max-attempts", type=int, default=500)
    p.add_argument("--max-seconds-per-level", type=float, default=60.0)
    p.add_argument("--outfile", type=str, default="sudoku_challenge.txt")
    p.add_argument("--best-effort", action="store_true", help="Write partial results if some levels fail")
    p.add_argument("--fallback-medium-presence", action="store_true", help="Relax Medium usage gate to presence-only in pipeline")
    p.add_argument("--accept-by-clueband", action="store_true", help="Fallback: accept Medium/Hard/Expert by clue-count bands + step floors if score is out-of-band")
    p.add_argument("--verbose", action="store_true")
    return p

def main(argv: Optional[List[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    log_phase("Starting Sudoku challenge generation")

    accepted_blocks: List[Dict[str,Any]] = []
    summary: List[str] = []

    for i, level in enumerate(LEVELS):
        lvl_seed = args.seed + i * 1_000_003
        log_phase(f"Generating {level} (seed={lvl_seed}, symmetry={args.symmetry}) ...")
        t0 = _now_ms()
        try:
            res = run_pipeline_for_level(
                target_level=level,
                seed=lvl_seed,
                symmetry=args.symmetry,
                max_attempts=args.max_attempts,
                max_wall_ms=int(args.max_seconds_per_level * 1000),
                require_medium_usage=(not args.fallback_medium_presence),
                score_mode=("hybrid" if args.accept_by_clueband else "strict"),
            )
        except Exception as e:
            log_phase(f"{level} FAILED (exception): {e}", is_error=True)
            if not args.best_effort:
                return 1
            summary.append(f"{level}: EXCEPTION {type(e).__name__}")
            continue

        dt = _now_ms() - t0
        if res.accepted:
            out = res.solution_outcome
            score = out.score if out else -1
            log_phase(f"{level} ACCEPTED in {dt} ms after {res.attempts} attempts (score={score})")
            accepted_blocks.append({
                "level": level,
                "grid": res.grid,
                "outcome": out,
                "attempts": res.attempts,
                "elapsed_ms": res.elapsed_ms,
                "reject_stats": res.reject_stats,
                "accept_reason": getattr(res, "accept_reason", ""),
                "seed": getattr(res, "seed", None),
                "symmetry": getattr(res, "symmetry", None),
            })
        else:
            top = _format_top_reasons(res.reject_stats)
            log_phase(f"{level} REJECTED after {res.attempts} attempts / {dt} ms | top reasons: {top}", is_error=True)
            summary.append(f"{level}: {top}")
            if not args.best_effort:
                return 2

    if not accepted_blocks:
        log_phase("No levels accepted. Nothing to write.", is_error=True)
        return 3

    # Try project writer first, then fallback
    wrote = _try_write_with_project_io(args.outfile, accepted_blocks)
    if not wrote:
        _fallback_write(args.outfile, accepted_blocks)

    ok_levels = ", ".join(b["level"] for b in accepted_blocks)
    if summary:
        log_phase(f"Completed with partial results. OK: [{ok_levels}]. Fail summary: {' | '.join(summary)}", is_error=False)
        return 0 if args.best_effort else 4

    log_phase(f"Completed successfully. OK: [{ok_levels}]")
    return 0

if __name__ == "__main__":
    sys.exit(main())
