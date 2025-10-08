from __future__ import annotations
from typing import List
from ..state import SudokuState
from .kfish import apply_kfish

def apply_swordfish(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 200,
) -> bool:
    # Swordfish is k-Fish with k=3
    return apply_kfish(state, log, step_counter, k=3, time_budget_ms=time_budget_ms)