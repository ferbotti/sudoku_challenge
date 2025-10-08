from __future__ import annotations
from typing import List
from ..state import SudokuState
from .kfish import apply_kfish

def apply_jellyfish(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 240,
) -> bool:
    # Jellyfish is k-Fish with k=4
    return apply_kfish(state, log, step_counter, k=4, time_budget_ms=time_budget_ms)