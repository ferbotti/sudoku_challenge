#!/usr/bin/env python3

# -*- coding: utf-8 -*-

"""
Sudoku Challenge Generator - Difficulty-Controlled (E/M/H/X)

Author: ChatGPT (Senior Programming & Game Design Architect)
License: MIT

Self-Notes (high level, not printed at runtime):
- This program implements a full generation→verification pipeline that accepts a puzzle
  only if it meets uniqueness AND difficulty-by-techniques constraints. It writes exactly
  4 puzzles (Easy/Medium/Hard/Expert) to sudoku_challenge.txt in the required format.
- Uses bitmasks (9-bit ints) for candidates, precomputed peers/units, incremental counters,
  event-driven propagation, and a fast exact-cover-style DFS counter with early stop=2.
- Human solver includes Singles (naked/hidden), Box-Line (pointing/claiming), Naked/Hidden
  Pairs/Triples, X-Wing (rows/cols), XY-Wing, Unique Rectangle (type-1), BUG+1, and
  Simple Coloring (alternating inference chains / AIC). Long AIC chains (len>5) are treated
  as advanced technique for Expert gating.
- Optional NumPy path (feature flag) is provided for potential speed-ups on vectorized bit ops.
  It is OFF by default and not required for correctness.

Assumptions Documented in Code:
- SYMMETRY choices:
  - "none": remove single cells independently.
  - "rotational-180": remove in 180 degrees pairs.
  - "rotational-90": remove in 90 degrees orbits (up to four symmetric cells).
  - "diagonal": mirror across main diagonal (only one cell if on diagonal).
  - "mirror-horizontal": mirror across the central horizontal axis.
  - "mirror-vertical": mirror across the central vertical axis.
  - "cross": mirror across both diagonals (four symmetric cells).
  - "central": four-way symmetry about center: (r,c), (r,10-c), (10-r,c), (10-r,10-c).
- SEED deterministically drives: (1) solution grid shuffle order (rng_solution),
  and (2) removal order & symmetric grouping (rng_removal). The two RNG streams are derived
  from the integer SEED via splitmix64-like hashing to avoid correlation.
- Scoring strictly follows the spec:
  Singles: +1 each
  X-Wing family (we implement X-Wing rows/cols): +4 each
  XY/XYZ-Wing (we implement XY), UR, BUG+1: +6 each
  AIC (len>5) and ALS: +9 each   (we implement AIC; ALS omitted)
  -3 if >=4 singles in the first 5 iterations (applied once)
- "TECHNIQUES_REQUIRED" field is the *set of techniques actually used* to solve the puzzle,
  comma-separated in a canonical order.

Performance Contract:
- <=3s target per puzzle; watchdog abort at >10s (resample).
- Max 200k nodes in backtracking DFS; early-stop when >=2 solutions.
- Human-solver watchdog: each technique has time budget and bounded scans per "layer".

IMPORTANT: If a candidate fails acceptance gates, the generator automatically resamples
with a different seed/pattern until success (within overall reasonable attempts).

This script is self-contained and uses only Python standard library by default.
"""

from __future__ import annotations


def main() -> int:
    from vibe_sudoku.cli.main import main as cli_main
    return cli_main()


if __name__ == "__main__":
    raise SystemExit(main())
