
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from dataclasses import dataclass, asdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

# Allow "python -m vibe_sudoku.tools.benchmark" from repo root
try:
    from vibe_sudoku.solver.solver import solve_human_with_logging  # type: ignore
except Exception:  # pragma: no cover
    # if executed as a script locally
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    from vibe_sudoku.solver.solver import solve_human_with_logging  # type: ignore


# ------------------------------
# Utilities
# ------------------------------

def _now_ms() -> int:
    return int(time.perf_counter_ns() // 1_000_000)

def _str_to_grid(s: str) -> List[int]:
    s = "".join(ch for ch in s if ch.isdigit() or ch in ".0")
    s = s.replace(".", "0")
    if len(s) != 81:
        raise ValueError(f"Puzzle string must have 81 chars (digits/dots/zeros), got {len(s)}")
    return [int(ch) for ch in s]

def _read_pack(path: str, *, puzzle_col: Optional[str]=None, ser_col: Optional[str]=None,
               hodoku_col: Optional[str]=None, hodoku_level_col: Optional[str]=None) -> List[Dict[str, Any]]:
    ext = os.path.splitext(path)[1].lower()
    rows: List[Dict[str, Any]] = []
    if ext in (".csv", ".tsv"):
        delim = "," if ext == ".csv" else "\t"
        with open(path, "r", encoding="utf-8", newline="") as f:
            rdr = csv.DictReader(f, delimiter=delim)
            for row in rdr:
                rows.append(dict(row))
    elif ext in (".jsonl", ".ndjson"):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rows.append(json.loads(line))
    else:
        # TXT: one puzzle per line
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s:
                    continue
                rows.append({"puzzle": s})

    # Normalize / select columns
    out: List[Dict[str, Any]] = []
    for r in rows:
        keys = {k.lower(): k for k in r.keys()}
        # Guess puzzle column if not provided
        pcol = puzzle_col or next((keys[k] for k in ("puzzle","grid","p","g") if k in keys), None)
        if not pcol:
            # try index 0 if dict came from csv
            if isinstance(r, dict):
                # pick first value
                pcol = list(r.keys())[0]
        puzzle_raw = r.get(pcol) if pcol else None
        if puzzle_raw is None:
            continue
        try:
            grid = _str_to_grid(str(puzzle_raw))
        except Exception:
            continue

        # Ratings (optional)
        def _as_float(x):
            try:
                return float(x)
            except Exception:
                return None

        ser = None
        if ser_col and ser_col in r:
            ser = _as_float(r.get(ser_col))
        else:
            # guess common names
            for name in ("ser","rating_ser","se","explainer","explainer_ser"):
                if name in keys:
                    ser = _as_float(r.get(keys[name]))
                    break

        hod = None
        if hodoku_col and hodoku_col in r:
            hod = _as_float(r.get(hodoku_col))
        else:
            for name in ("hodoku","rating_hodoku","hod","hodoku_score"):
                if name in keys:
                    hod = _as_float(r.get(keys[name]))
                    break

        hod_level = None
        if hodoku_level_col and hodoku_level_col in r:
            hod_level = str(r.get(hodoku_level_col))
        else:
            for name in ("hodoku_level","level_hodoku","hod_level","level"):
                if name in keys:
                    hod_level = str(r.get(keys[name]))
                    break

        out.append({
            "puzzle": grid,
            "ser": ser,
            "hodoku": hod,
            "hodoku_level": hod_level,
        })
    return out


# ------------------------------
# Score v2 (self-contained)
# ------------------------------

_WEIGHTS_V2: Dict[str, int] = {
    "Naked Single": 2, "Hidden Single": 2, "Box-Line Reduction": 3,
    "Naked Pair": 4, "Hidden Pair": 6, "Naked Triple": 6, "Hidden Triple": 7,
    "X-Wing": 12, "Finned X-Wing": 16, "Swordfish": 20, "Finned Swordfish": 24,
    "Jellyfish": 28, "Finned Jellyfish": 32, "W-Wing": 10, "Skyscraper": 10,
    "Two-String Kite": 10, "XY-Wing": 8, "X-Chain": 10, "XY-Chain": 12,
    "ALS-X": 16, "BUG+1": 12, "Unique Rectangle": 12, "UR": 12,
}

def compute_score_v2_from_outcome(outcome: Any, level: str) -> int:
    techs: List[str] = (getattr(outcome, "techniques_used", None) or [])
    s = 0
    for t in techs:
        s += _WEIGHTS_V2.get((t or "").strip(), 0)
    # chain bonus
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
        s = max(s, {"Easy": 16, "Medium": 32, "Hard": 64, "Expert": 110}.get((level or "Medium"), 32))
    return int(s)


# ------------------------------
# Correlations
# ------------------------------

def _pearson(xs: List[float], ys: List[float]) -> Optional[float]:
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs)/n
    mean_y = sum(ys)/n
    num = sum((x-mean_x)*(y-mean_y) for x,y in zip(xs,ys))
    denx = math.sqrt(sum((x-mean_x)**2 for x in xs))
    deny = math.sqrt(sum((y-mean_y)**2 for y in ys))
    if denx == 0 or deny == 0:
        return None
    return num/(denx*deny)

def _ranks(vals: List[float]) -> List[float]:
    # Average ranks for ties
    pairs = sorted((v,i) for i,v in enumerate(vals))
    ranks = [0.0]*len(vals)
    i = 0
    while i < len(pairs):
        j = i
        while j+1 < len(pairs) and pairs[j+1][0] == pairs[i][0]:
            j += 1
        avg_rank = (i + j)/2 + 1
        for k in range(i, j+1):
            ranks[pairs[k][1]] = avg_rank
        i = j+1
    return ranks

def _spearman(xs: List[float], ys: List[float]) -> Optional[float]:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    rx = _ranks(xs)
    ry = _ranks(ys)
    return _pearson(rx, ry)


# ------------------------------
# Benchmark
# ------------------------------

@dataclass
class BenchRow:
    idx: int
    ser: Optional[float]
    hodoku: Optional[float]
    hodoku_level: Optional[str]
    score_v2: int
    steps: int
    time_ms: int

def run_benchmark(pack_path: str, *, puzzle_col: Optional[str]=None, ser_col: Optional[str]=None,
                  hodoku_col: Optional[str]=None, hodoku_level_col: Optional[str]=None,
                  limit: Optional[int]=None, level_hint: Optional[str]=None,
                  step_cap: int=1800, time_budget_ms: Optional[int]=None,
                  out_csv: Optional[str]=None, plot_path: Optional[str]=None) -> Dict[str, Any]:
    rows = _read_pack(pack_path, puzzle_col=puzzle_col, ser_col=ser_col,
                      hodoku_col=hodoku_col, hodoku_level_col=hodoku_level_col)
    if limit:
        rows = rows[:limit]

    results: List[BenchRow] = []
    start_all = _now_ms()

    for idx, r in enumerate(rows):
        grid = r["puzzle"]
        level = level_hint or "Medium"
        t0 = _now_ms()
        outcome = solve_human_with_logging(grid, level=level, step_cap=step_cap, time_budget_ms=time_budget_ms)
        outcome.recompute_metrics()
        score_v2 = compute_score_v2_from_outcome(outcome, level)
        elapsed = _now_ms() - t0
        results.append(BenchRow(
            idx=idx,
            ser=r.get("ser"),
            hodoku=r.get("hodoku"),
            hodoku_level=r.get("hodoku_level"),
            score_v2=score_v2,
            steps=getattr(outcome, "steps", 0),
            time_ms=elapsed,
        ))

    # Correlations with SER / Hodoku (if provided)
    ser_pairs = [(row.ser, row.score_v2) for row in results if row.ser is not None]
    hod_pairs = [(row.hodoku, row.score_v2) for row in results if row.hodoku is not None]

    ser_pear = _pearson([a for a,_ in ser_pairs], [b for _,b in ser_pairs]) if ser_pairs else None
    ser_spear = _spearman([a for a,_ in ser_pairs], [b for _,b in ser_pairs]) if ser_pairs else None
    hod_pear = _pearson([a for a,_ in hod_pairs], [b for _,b in hod_pairs]) if hod_pairs else None
    hod_spear = _spearman([a for a,_ in hod_pairs], [b for _,b in hod_pairs]) if hod_pairs else None

    summary = {
        "n": len(results),
        "elapsed_ms": _now_ms() - start_all,
        "with_SER": len(ser_pairs),
        "with_Hodoku": len(hod_pairs),
        "SER_pearson": ser_pear,
        "SER_spearman": ser_spear,
        "Hodoku_pearson": hod_pear,
        "Hodoku_spearman": hod_spear,
        "avg_steps": sum(r.steps for r in results)/len(results) if results else 0.0,
        "avg_time_ms": sum(r.time_ms for r in results)/len(results) if results else 0.0,
    }

    # Save CSV if requested
    if out_csv:
        fieldnames = ["idx","score_v2","steps","time_ms","ser","hodoku","hodoku_level"]
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            for row in results:
                w.writerow({
                    "idx": row.idx,
                    "score_v2": row.score_v2,
                    "steps": row.steps,
                    "time_ms": row.time_ms,
                    "ser": row.ser,
                    "hodoku": row.hodoku,
                    "hodoku_level": row.hodoku_level,
                })

    # Optional plots
    if plot_path and (ser_pairs or hod_pairs):
        try:
            import matplotlib.pyplot as plt  # type: ignore
            plt.figure()
            plotted = False
            if ser_pairs:
                xs = [a for a,_ in ser_pairs]
                ys = [b for _,b in ser_pairs]
                plt.scatter(xs, ys, label=f"SER (r={ser_pear:.3f if ser_pear is not None else float('nan')})")
                plotted = True
            if hod_pairs:
                xs2 = [a for a,_ in hod_pairs]
                ys2 = [b for _,b in hod_pairs]
                plt.scatter(xs2, ys2, marker='x', label=f"Hodoku (r={hod_pear:.3f if hod_pear is not None else float('nan')})")
                plotted = True
            if plotted:
                plt.xlabel("Reference rating (SER/Hodoku)")
                plt.ylabel("Score v2")
                plt.legend()
                plt.tight_layout()
                plt.savefig(plot_path, dpi=140)
                plt.close()
        except Exception:
            # plotting optional
            pass

    return {"summary": summary, "results": [asdict(r) for r in results]}


# ------------------------------
# CLI
# ------------------------------

def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Benchmark harness for Sudoku solver (Score v2) with SER/Hodoku correlations.")
    ap.add_argument("--pack", required=True, help="Path to pack file (csv/tsv/jsonl/txt).")
    ap.add_argument("--puzzle-col", default=None, help="Column with puzzle grid (if csv/jsonl).")
    ap.add_argument("--ser-col", default=None, help="Column with SER rating (if csv/jsonl).")
    ap.add_argument("--hodoku-col", default=None, help="Column with Hodoku numeric rating (if csv/jsonl).")
    ap.add_argument("--hodoku-level-col", default=None, help="Column with Hodoku level (if csv/jsonl).")
    ap.add_argument("--limit", type=int, default=None, help="Limit number of puzzles.")
    ap.add_argument("--level", default="Medium", help="Level hint to the solver (default: Medium).")
    ap.add_argument("--step-cap", type=int, default=1800, help="Max solver steps (default: 1800).")
    ap.add_argument("--time-budget-ms", type=int, default=None, help="Per-puzzle time budget in milliseconds.")
    ap.add_argument("--out-csv", default=None, help="Save per-puzzle results to CSV path.")
    ap.add_argument("--plot", default=None, help="Optional path to save scatter plot (PNG).")

    args = ap.parse_args(argv)

    res = run_benchmark(
        pack_path=args.pack,
        puzzle_col=args.puzzle_col,
        ser_col=args.ser_col,
        hodoku_col=args.hodoku_col,
        hodoku_level_col=args.hodoku_level_col,
        limit=args.limit,
        level_hint=args.level,
        step_cap=args.step_cap,
        time_budget_ms=args.time_budget_ms,
        out_csv=args.out_csv,
        plot_path=args.plot,
    )

    s = res["summary"]
    print(f"Processed {s['n']} puzzles in {s['elapsed_ms']} ms")
    print(f"SER: n={s['with_SER']} pearson={s['SER_pearson']} spearman={s['SER_spearman']}")
    print(f"Hodoku: n={s['with_Hodoku']} pearson={s['Hodoku_pearson']} spearman={s['Hodoku_spearman']}")
    print(f"Avg steps={s['avg_steps']:.2f}, avg time={s['avg_time_ms']:.1f} ms")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
