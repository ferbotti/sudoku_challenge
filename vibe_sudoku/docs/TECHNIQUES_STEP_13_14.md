
# Step 13–14 — Export de logs (JSON) e Sumário Markdown

## Novidades
- **Helpers** (`cli/export.py`):
  - `outcome_to_jsonable(outcome)`: normaliza o `SolveOutcome` para JSON.
  - `write_level_log(dir, payload)`: grava um JSON por nível aceito.
  - `build_markdown_summary(accepted_blocks)`: string `.md` com métricas e top técnicas.
- **CLI** (`vibe_sudoku/cli/main.py`):
  - `--save-logs-dir <DIR>`: salva `LEVEL_seedSEED.json` para cada nível aceito.
  - `--save-summary <PATH>`: escreve um `.md` consolidado da execução.

## Exemplo
```bash
python sudchallenge.py --seed 12345 --save-logs-dir logs --save-summary run.md
```

## Testes
```bash
python -m pytest -q vibe_sudoku/tests/cli/test_export_helpers.py
```
