from __future__ import annotations

from typing import Callable, List

from ..state import SudokuState
from .box_line import apply_box_line_reduction as apply_box_line
from .bug_plus_one import apply_bug_plus_one
from .coloring import apply_aic_coloring
from .pairs_triples import (
    apply_hidden_pairs,
    apply_hidden_triples,
    apply_naked_pairs,
    apply_naked_triples,
)
from .singles import apply_hidden_singles
from .unique_rectangle import apply_unique_rectangle_type1
from .xwing import apply_xwing
from .xy_wing import apply_xy_wing

TechniqueLayer = Callable[[], bool]


def layers_for_level(level: str, state: SudokuState, log: List[dict], step_counter: List[int]) -> List[TechniqueLayer]:
    """Return the ordered list of technique callables permitted for ``level``."""

    layers: List[TechniqueLayer] = [
        lambda: state.process_singles_queue(log, step_counter, time_budget_ms=250),
        lambda: apply_hidden_singles(state, log, step_counter),
        lambda: apply_box_line(state, log, step_counter),
        lambda: apply_hidden_pairs(state, log, step_counter),
        lambda: apply_naked_pairs(state, log, step_counter),
        lambda: apply_hidden_triples(state, log, step_counter),
        lambda: apply_naked_triples(state, log, step_counter),
    ]

    if level in ("Medium", "Hard", "Expert"):
        xwing_usage = {"count": 0}

        def limited_xwing() -> bool:
            if level == "Medium" and xwing_usage["count"] >= 1:
                return False

            before_len = len(log)
            progressed = apply_xwing(
                state,
                log,
                step_counter,
                max_patterns=1 if level == "Medium" else None,
            )

            if progressed and level == "Medium":
                new_entries = log[before_len:]
                xwing_usage["count"] += sum(1 for entry in new_entries if entry.get("technique") == "X-Wing")
                if xwing_usage["count"] > 1:
                    xwing_usage["count"] = 1

            return progressed

        layers.append(limited_xwing)

    if level in ("Hard", "Expert"):
        layers.extend(
            [
                lambda: apply_xy_wing(state, log, step_counter),
                lambda: apply_unique_rectangle_type1(state, log, step_counter),
                lambda: apply_bug_plus_one(state, log, step_counter),
            ]
        )

    if level == "Expert":
        layers.extend(
            [
                lambda: apply_aic_coloring(state, log, step_counter, long_chain_only=True),
                lambda: apply_aic_coloring(state, log, step_counter, long_chain_only=False),
            ]
        )

    return layers


def preview_layers(level: str, state: SudokuState, log: List[dict], step_counter: List[int]) -> List[TechniqueLayer]:
    """Return technique layers used for preview passes."""
    return layers_for_level(level, state, log, step_counter)


__all__ = ["layers_for_level", "preview_layers"]
