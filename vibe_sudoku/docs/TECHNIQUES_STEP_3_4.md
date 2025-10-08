# Step 3 & 4 — Introduce Swordfish (k-Fish) and integrate by level

## What changed
- **New technique**: `vibe_sudoku/solver/techniques/swordfish.py`
  - Implements row-based and column-based **Swordfish (k=3)**.
  - Uses `state.eliminate(idx, d)` for safe candidate removal with delta tracking.
  - Logs `{"technique": "Swordfish", "digit": d, "units": {...}, "eliminations": [...], "duration_ms": ...}`.
- **Registry integration**: added **Swordfish** for `Hard` and `Expert` levels right after `X-Wing`.
- **Ranking & score**: `Swordfish` added to `TECH_RANK=5` and `TECH_SCORE=30`.
- **Tests**: `tests/solver/test_swordfish_basic.py` builds a **synthetic candidate pattern** that matches
  a Swordfish (row-based) and asserts an elimination and proper logging.

## How to run tests
```bash
python -m pytest -q vibe_sudoku/tests/solver/test_swordfish_basic.py
```

## Notes
- The synthetic test directly shapes `state.cand` to induce the Swordfish pattern—useful for unit-level
  validation without needing a hard-to-find real puzzle case.
- Next steps (optional): generalize to **k-Fish** with a parameter (2,3,4) to cover Jellyfish later.