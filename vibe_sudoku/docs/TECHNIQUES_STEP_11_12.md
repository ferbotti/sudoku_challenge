# Step 11–12 — Fixtures de técnicas (k-Fish) + testes com as layers

## O que foi adicionado
- **Fixtures sintéticas** em `tests/fixtures/fish_cases.py` para **X-Wing**, **Swordfish** e **Jellyfish** (versões por linhas).
- **Teste de integração leve** `tests/solver/test_fish_fixtures_layers.py` que roda as **layers** por nível
  até estabilizar e verifica se a técnica esperada aparece no log.

## Por que sintéticas?
Puzzles *reais* que forçam especificamente um padrão são valiosos, mas difíceis de manter. As fixtures sintéticas
criam o **estado de candidatos** (sem grid completo) que reproduz exatamente as condições de k-Fish — ótimo para
regressão rápida e determinística.

## Próximo passo (opcional)
- Criar uma pasta `tests/fixtures/puzzles/` com casos reais (ex.: `*.sdk`/`*.txt`) e um pequeno loader;
- Escrever testes com `solve_grid(...)` e `--require-*` ativados, marcando-os como `slow`.

## Como rodar
```bash
python -m pytest -q vibe_sudoku/tests/solver/test_fish_fixtures_layers.py
```