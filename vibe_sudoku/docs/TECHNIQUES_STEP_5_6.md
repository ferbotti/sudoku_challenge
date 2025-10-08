# Step 5 & 6 — Generic k-Fish + Jellyfish (Expert)

## What changed
- **Generic engine**: `techniques/kfish.py` implements a reusable k-Fish detector (`k=2,3,4`).
- **Swordfish** now reuses k-Fish with `k=3` (API intact).
- **Jellyfish** (`k=4`) added for **Expert** level only.
- **Registry** updated: `apply_jellyfish` anexado ao nível Expert.
- **Ranking/Scoring**: `Jellyfish` em `TECH_RANK=6`, `TECH_SCORE=40`.
- **Tests**: `tests/solver/test_jellyfish_basic.py` com cenário sintético.

## Run tests
```bash
python -m pytest -q vibe_sudoku/tests/solver/test_jellyfish_basic.py
```