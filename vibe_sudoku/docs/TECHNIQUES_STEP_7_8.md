# Step 7 & 8 — Per-technique caps & budgets + CLI overrides

## Novidades
- **Constantes configuráveis** (env/CLI): `XWING_BUDGET_MS`, `SWORDFISH_BUDGET_MS`, `JELLYFISH_BUDGET_MS` e caps `XWING_CAP_MEDIUM`, `HARD_SWORDFISH_CAP`, `EXPERT_JELLYFISH_CAP`.
- **Registry** atualizado para respeitar os caps e passar budgets.
- **CLI** (`vibe_sudoku/cli/main.py`) com flags para override em runtime:
  - `--cap-xwing-medium`, `--budget-xwing-ms`
  - `--cap-swordfish-hard`, `--budget-swordfish-ms`
  - `--cap-jellyfish-expert`, `--budget-jellyfish-ms`

## Exemplo de uso
```bash
python sudchallenge.py --seed 12345 --cap-xwing-medium 2 --budget-xwing-ms 120   --cap-swordfish-hard 1 --budget-swordfish-ms 150   --cap-jellyfish-expert 1 --budget-jellyfish-ms 180
```

## Env vars alternativas
```bash
# Linux/macOS
export VIBE_XWING_BUDGET_MS=120
export VIBE_SWORDFISH_BUDGET_MS=150
export VIBE_JELLYFISH_BUDGET_MS=180
export VIBE_HARD_SWORDFISH_CAP=1
export VIBE_EXPERT_JELLYFISH_CAP=1
```

Rode os testes:
```bash
python -m pytest -q vibe_sudoku/tests/solver/test_caps_and_budgets.py
```