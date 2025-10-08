# Step 15–16 — XY-Wing e XYZ-Wing

## O que foi adicionado
- `solver/techniques/xy_wings.py` com:
  - `apply_xy_wing(state, log, step)`
  - `apply_xyz_wing(state, log, step)` (**forma segura**: pincers no mesmo bloco do pivô)
- Fixtures: `tests/fixtures/wing_cases.py` criando estados mínimos para disparar cada técnica.
- Testes: `tests/solver/test_xy_xyz_wing.py` validando eliminação e logging.

## Integração nas layers (opcional, se quiser usar no pipeline)
Se o seu `registry.layers_for_level(...)` já organiza as técnicas por nível, inclua as wings em *Hard/Expert* após X-Wing, por exemplo:

```python
# em vibe_sudoku/solver/techniques/registry.py (exemplo)
from .xy_wings import apply_xy_wing, apply_xyz_wing

def layers_for_level(level, state, log, step):
    layers = [ ... ]
    if level in ("Hard","Expert"):
        layers.append(lambda: apply_xy_wing(state, log, step))
        layers.append(lambda: apply_xyz_wing(state, log, step))
    return layers
```

## Como rodar
```bash
python -m pytest -q vibe_sudoku/tests/solver/test_xy_xyz_wing.py
```