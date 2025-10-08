from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

from vibe_sudoku.generator.pipeline import run_pipeline_for_level
from vibe_sudoku.io.writer import write_jsonl, write_text


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Sudoku Challenge Generator")
    p.add_argument("--seed", type=int, default=12345)
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--best-effort", action="store_true", help="Save accepted puzzles even if some levels fail.")
    p.add_argument("--out-dir", type=Path, default=Path("."))
    p.add_argument("--save-logs-dir", type=Path, default=None)
    p.add_argument("--symmetry", type=str, default="random")
    return p.parse_args()


def main() -> int:
    args = _parse_args()
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # Level seeds use stable offsets for reproducibility across runs
    base_seed = int(args.seed)
    level_plan = [
        ("Easy", base_seed + 0),
        ("Medium", base_seed + 1012348),
        ("Hard", base_seed + 2012351),
        ("Expert", base_seed + 3012354),
    ]

    accepted: List[Dict[str, Any]] = []
    produced: List[Dict[str, Any]] = []

    from vibe_sudoku.cli.export import outcome_to_jsonable

    for level, level_seed in level_plan:
        try:
            # Prefer richer signature; fall back gracefully if not supported.
            res = run_pipeline_for_level(
                level=level,
                seed=level_seed,
                symmetry=args.symmetry,
                verbose=args.verbose,
                save_logs_dir=args.save_logs_dir,
            )
        except TypeError:
            res = run_pipeline_for_level(level, level_seed, args.symmetry)
        except Exception as e:
            if args.verbose:
                print(f"[ERROR] {level} failed: {e}")
            res = {"accept": "reject", "grid": "", "solution": "", "attempts": 0, "elapsed_ms": 0}

        item = outcome_to_jsonable(level=level, seed=level_seed, symmetry=args.symmetry, result=res or {})
        produced.append(item)
        if args.verbose:
            # Per-level concise summary to restore useful stdout signal
            print(
                f"[{level}] seed={level_seed} "
                f"accept={item.get('accept')} attempts={item.get('attempts')} "
                f"elapsed_ms={item.get('elapsed_ms')} clues={item.get('clues')} "
                f"score_v2={item.get('score_v2')} steps={item.get('log_steps')} "
                f"rank_max={item.get('rank_max','-')}"
            )
        if item.get("accept") == "ok":
            accepted.append(item)

    # Persist
    target = accepted if args.best_effort else produced
    # JSONL (primary consumer for FE): contains log, log_norm, log_steps, score_v2, score_band
    write_jsonl(target, out_dir / "SUDOKU_CHALLENGE_v1.jsonl")
    # TXT legacy (human-readable)
    write_text(target, out_dir / "sudoku_challenge.txt")

    if args.verbose:
        ok_levels = [i["level"] for i in target if i.get("accept") == "ok"]
        print(f"[INFO] Completed. OK: {ok_levels}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
