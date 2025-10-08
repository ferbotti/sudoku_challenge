# Step 9–10 — Gates de presença (Swordfish/Jellyfish) + Flags no CLI

## Novidades
- Duas flags **opcionais** para endurecer a aceitação por nível:
  - `--require-swordfish-hard`: exige pelo menos 1 **Swordfish** no nível *Hard*.
  - `--require-jellyfish-expert`: exige pelo menos 1 **Jellyfish** no nível *Expert*.
- Variáveis de ambiente equivalentes (booleans 0/1):  
  `VIBE_REQUIRE_SWORDFISH_HARD`, `VIBE_REQUIRE_JELLYFISH_EXPERT`.
- Implementado dentro de `verify_techniques_and_score(...)` no solver; o pipeline usa este verificador.

## Uso
```bash
python sudchallenge.py --seed 12345 --require-swordfish-hard --require-jellyfish-expert
```

## Testes
```bash
python -m pytest -q vibe_sudoku/tests/generator/test_acceptance_gates_fish.py
```