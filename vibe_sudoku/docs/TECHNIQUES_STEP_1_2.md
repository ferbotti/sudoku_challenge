# Step 1 & 2 — Consolidate Pairs/Triples and Harden X-Wing

This patch adds **safety tests** for `Naked/Hidden Pairs/Triples` and for `X-Wing`, and documents
the execution flow. The goal is to let us evolve techniques incrementally with confidence.

## What changed
- `tests/solver/test_pairs_triples_safety.py`: invariant checks for all four pair/triple techniques.
- `tests/solver/test_xwing_safety.py`: invariant check for X-Wing with `max_patterns=1` and a strict time budget.
- No behavior change is required in the engine; these tests validate that techniques **only eliminate** candidates
  and never assign digits or expand candidate sets.

## How to run
```bash
# inside your venv
pytest -q vibe_sudoku/tests/solver/test_pairs_triples_safety.py
pytest -q vibe_sudoku/tests/solver/test_xwing_safety.py
```

## Notes
- To enable deeper internal consistency checks during development, set:
  ```bash
  export VIBE_SUDOKU_ASSERT_STATE=1
  ```
- `X-Wing` already supports `max_patterns` gating (used for **Medium** level), keep this behavior
  while we prepare to extend to `k-Fish` (Swordfish) in the next steps.