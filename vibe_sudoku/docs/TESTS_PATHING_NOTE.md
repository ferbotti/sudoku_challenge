# NOTE — Running tests locally (path setup)

If you see `ModuleNotFoundError: No module named 'vibe_sudoku'`, ensure the **repository root** is on `sys.path`.
These tests compute:
```python
ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT))
```
which works with the nested layout:
```
<repo_root>/vibe_sudoku/       # outer folder
    ├── tests/...
    └── vibe_sudoku/           # Python package root
        ├── solver/
        └── ...
```
Alternatively, run from repo root:
```
python -m pytest -q vibe_sudoku/tests/solver/test_pairs_triples_safety.py
```