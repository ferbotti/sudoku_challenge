from __future__ import annotations

from typing import Callable, List

from ..state import SudokuState
from .. import solver as _solver_cfg

# Core/basic
from .singles import apply_hidden_singles
from .box_line import apply_box_line_reduction as apply_box_line
from .pairs_triples import (
    apply_hidden_pairs,
    apply_hidden_triples,
    apply_naked_pairs,
    apply_naked_triples,
)

# Medium
from .xwing import apply_xwing

# Hard / Expert
from .xy_wings import apply_xy_wing, apply_xyz_wing
from .unique_rectangle import (
    apply_unique_rectangle_type1 as apply_ur_t1,
    apply_unique_rectangle_type2 as apply_ur_t2,
    apply_unique_rectangle_type3 as apply_ur_t3,
    apply_unique_rectangle_type4 as apply_ur_t4,
)
from .bug_plus_one import apply_bug_plus_one
from .swordfish import apply_swordfish
from .jellyfish import apply_jellyfish
from .coloring import apply_aic_coloring

TechniqueLayer = Callable[[], bool]


def layers_for_level(level: str, state: SudokuState, log: List[dict], step_counter: List[int]) -> List[TechniqueLayer]:
    """Return the ordered list of technique callables permitted for ``level``.

    Items 1 & 2:
      1) Integrate XY-Wing and XYZ-Wing for Hard/Expert levels.
      2) Integrate Unique Rectangle (T1–T4) and BUG+1 for Hard/Expert; 
         gates for UR/BUG(+1) are optional and enforced in the verifier (solver.verify_techniques_and_score)
         via env toggles (VIBE_REQUIRE_UR_HARD, VIBE_REQUIRE_BUG_HARD, VIBE_REQUIRE_BUGPLUSONE_EXPERT).
    """
    layers: List[TechniqueLayer] = [
        # Always flush singles first
        lambda: state.process_singles_queue(log, step_counter, time_budget_ms=250),
        lambda: apply_hidden_singles(state, log, step_counter),
        lambda: apply_box_line(state, log, step_counter),
        lambda: apply_hidden_pairs(state, log, step_counter),
        lambda: apply_naked_pairs(state, log, step_counter),
        lambda: apply_hidden_triples(state, log, step_counter),
        lambda: apply_naked_triples(state, log, step_counter),
    ]

    # ---- Medium additions ----
    if level in ("Medium", "Hard", "Expert"):
        # Cap X-Wing usage for Medium as per _solver_cfg.XWING_CAP_MEDIUM
        xwing_usage = {"count": 0}
        def limited_xwing() -> bool:
            if xwing_usage["count"] >= (_solver_cfg.XWING_CAP_MEDIUM or 0):
                return False
            before = len(log)
            progressed = apply_xwing(state, log, step_counter, time_budget_ms=_solver_cfg.SWORDFISH_BUDGET_MS)
            if progressed:
                # Count only actual X-Wing entries
                new = log[before:]
                xwing_usage["count"] += sum(1 for e in new if (e.get("technique") == "X-Wing"))
            return progressed
        layers.append(limited_xwing)

    # ---- Hard / Expert additions ----
    if level in ("Hard", "Expert"):

        # Swordfish (capped) 
        swordfish_usage = {"count": 0}
        def limited_swordfish() -> bool:
            if swordfish_usage["count"] >= (_solver_cfg.HARD_SWORDFISH_CAP or 0):
                return False
            before = len(log)
            progressed = apply_swordfish(state, log, step_counter, time_budget_ms=_solver_cfg.SWORDFISH_BUDGET_MS)
            if progressed:
                new = log[before:]
                swordfish_usage["count"] += sum(1 for e in new if (e.get("technique") == "Swordfish"))
            return progressed
        layers.append(limited_swordfish)

        # XY / XYZ Wing
        layers.extend([
            lambda: apply_xy_wing(state, log, step_counter),
            lambda: apply_xyz_wing(state, log, step_counter),
        ])

        # Unique Rectangle T1–T4
        layers.extend([
            lambda: apply_ur_t1(state, log, step_counter),
            lambda: apply_ur_t2(state, log, step_counter),
            lambda: apply_ur_t3(state, log, step_counter),
            lambda: apply_ur_t4(state, log, step_counter),
        ])

        # BUG+1
        layers.append(lambda: apply_bug_plus_one(state, log, step_counter))

    # ---- Expert-only extras ----
    if level == "Expert":
        # Jellyfish (k=4) with small budget; optional gating happens in verifier
        layers.append(lambda: apply_jellyfish(state, log, step_counter, time_budget_ms=_solver_cfg.JELLYFISH_BUDGET_MS))

        # AIC coloring (both long/short chains)
        layers.extend([
            lambda: apply_aic_coloring(state, log, step_counter, long_chain_only=True),
            lambda: apply_aic_coloring(state, log, step_counter, long_chain_only=False),
        ])

    return layers


def preview_layers(level: str, state: SudokuState, log: List[dict], step_counter: List[int]) -> List[TechniqueLayer]:
    """Return technique layers used for preview passes (same as main)."""
    return layers_for_level(level, state, log, step_counter)


__all__ = ["layers_for_level", "preview_layers"]
