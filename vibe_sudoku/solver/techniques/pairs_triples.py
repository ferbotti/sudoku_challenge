from __future__ import annotations

import os
from itertools import combinations
from typing import Dict, Iterable, List, Sequence, Tuple

from vibe_sudoku.core.bitmask import ALL_MASK, BIT
from vibe_sudoku.core.grid import I_TO_RC, UNITS
from vibe_sudoku.core.types import Telemetry
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

Unit = List[int]

ASSERT_CONSISTENCY_ENABLED = os.environ.get("VIBE_SUDOKU_ASSERT_STATE", "").lower() in {"1", "true", "yes", "on"}
try:
    ASSERT_CONSISTENCY_FREQUENCY = max(1, int(os.environ.get("VIBE_SUDOKU_ASSERT_FREQ", "16")))
except ValueError:
    ASSERT_CONSISTENCY_FREQUENCY = 16


def _cell_label(cell: int) -> str:
    r, c = i_to_rc(cell)
    return f"r{r + 1}c{c + 1}"


def _iter_bits(mask: int) -> Iterable[int]:
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def _unsolved_snapshot(state: SudokuState, unit: Unit) -> Tuple[List[int], List[int]]:
    cells: List[int] = []
    masks: List[int] = []
    for cell in unit:
        if state.grid[cell] != 0:
            continue
        mask = state.cand[cell]
        if mask == 0:
            continue
        cells.append(cell)
        masks.append(mask)
    return cells, masks


def _positions_by_digit(masks: List[int]) -> List[int]:
    mapping = [0] * 9
    for pos, mask in enumerate(masks):
        for digit_idx in _iter_bits(mask):
            mapping[digit_idx] |= 1 << pos
    return mapping


def _hidden_pair_patterns(masks: List[int]) -> Iterable[Tuple[int, int]]:
    positions = _positions_by_digit(masks)
    for d1 in range(9):
        mask1 = positions[d1]
        if mask1.bit_count() != 2:
            continue
        for d2 in range(d1 + 1, 9):
            if positions[d2] == mask1:
                yield mask1, BIT[d1] | BIT[d2]


def _hidden_triple_patterns(masks: List[int]) -> Iterable[Tuple[int, int]]:
    positions = _positions_by_digit(masks)
    for d1, d2, d3 in combinations(range(9), 3):
        m1 = positions[d1]
        m2 = positions[d2]
        m3 = positions[d3]
        if not m1 or not m2 or not m3:
            continue
        union = m1 | m2 | m3
        if union.bit_count() != 3:
            continue
        yield union, BIT[d1] | BIT[d2] | BIT[d3]


def _naked_pair_patterns(masks: List[int]) -> Iterable[Tuple[int, int]]:
    seen: Dict[int, int] = {}
    for pos, mask in enumerate(masks):
        if mask.bit_count() != 2:
            continue
        seen[mask] = seen.get(mask, 0) | (1 << pos)
    for mask, positions in seen.items():
        if positions.bit_count() == 2:
            yield positions, mask


def _naked_triple_patterns(masks: List[int]) -> Iterable[Tuple[int, int]]:
    candidates = [(pos, mask) for pos, mask in enumerate(masks) if 2 <= mask.bit_count() <= 3]
    for (p1, m1), (p2, m2), (p3, m3) in combinations(candidates, 3):
        union = m1 | m2 | m3
        if union.bit_count() != 3:
            continue
        positions = (1 << p1) | (1 << p2) | (1 << p3)
        yield positions, union


def _eliminate_mask(state: SudokuState, cell: int, mask: int, eliminations: List[dict]) -> bool:
    for digit_idx in _iter_bits(mask):
        digit = digit_idx + 1
        if not state.eliminate(cell, digit):
            return False
        eliminations.append({"cell": _cell_label(cell), "digit": digit})
    return True


def assert_consistency(state: SudokuState) -> None:
    for idx, value in enumerate(state.grid):
        r, c = I_TO_RC[idx]
        b = (r // 3) * 3 + (c // 3)
        if value != 0:
            expected = 0
        else:
            expected = ALL_MASK & ~(state.row_mask[r] | state.col_mask[c] | state.box_mask[b])
        if expected != state.cand[idx]:
            raise AssertionError(
                f"Candidate mask mismatch at r{r + 1}c{c + 1}: expected {expected:09b}, found {state.cand[idx]:09b}"
            )


def _record_step(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    technique: str,
    eliminations: List[dict],
    pattern_cells: List[str],
    start_ms: int,
) -> None:
    step_counter[0] += 1
    log.append(
        {
            "step": step_counter[0],
            "technique": technique,
            "placements": [],
            "eliminations": eliminations,
            "pattern_cells": pattern_cells,
            "state": {
                "remaining_zeros": state.remaining_zeros,
                "singles_in_queue": len(state.singles_queue),
            },
            "duration_ms": max(1, now_ms() - start_ms),
        }
    )
    if ASSERT_CONSISTENCY_ENABLED and (step_counter[0] % ASSERT_CONSISTENCY_FREQUENCY == 0):
        assert_consistency(state)


def apply_hidden_pairs(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 140,
) -> bool:
    start_ms = now_ms()
    for unit in UNITS:
        if now_ms() - start_ms > time_budget_ms:
            break
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 2:
            continue
        for positions_mask, allowed_mask in _hidden_pair_patterns(masks):
            eliminations: List[dict] = []
            for pos in _iter_bits(positions_mask):
                cell = cells[pos]
                remove_mask = state.cand[cell] & ~allowed_mask
                if not remove_mask:
                    continue
                if not _eliminate_mask(state, cell, remove_mask, eliminations):
                    return False
            if eliminations:
                pattern_cells = [_cell_label(cells[pos]) for pos in _iter_bits(positions_mask)]
                _record_step(state, log, step_counter, "Hidden Pair", eliminations, pattern_cells, start_ms)
                return True
    return False


def apply_hidden_triples(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 160,
) -> bool:
    start_ms = now_ms()
    for unit in UNITS:
        if now_ms() - start_ms > time_budget_ms:
            break
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 3:
            continue
        for positions_mask, allowed_mask in _hidden_triple_patterns(masks):
            eliminations: List[dict] = []
            for pos in _iter_bits(positions_mask):
                cell = cells[pos]
                remove_mask = state.cand[cell] & ~allowed_mask
                if not remove_mask:
                    continue
                if not _eliminate_mask(state, cell, remove_mask, eliminations):
                    return False
            if eliminations:
                pattern_cells = [_cell_label(cells[pos]) for pos in _iter_bits(positions_mask)]
                _record_step(state, log, step_counter, "Hidden Triple", eliminations, pattern_cells, start_ms)
                return True
    return False


def apply_naked_pairs(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 150,
) -> bool:
    start_ms = now_ms()
    for unit in UNITS:
        if now_ms() - start_ms > time_budget_ms:
            break
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 2:
            continue
        for positions_mask, digits_mask in _naked_pair_patterns(masks):
            eliminations: List[dict] = []
            for pos, cell in enumerate(cells):
                if (positions_mask >> pos) & 1:
                    continue
                remove_mask = state.cand[cell] & digits_mask
                if not remove_mask:
                    continue
                if not _eliminate_mask(state, cell, remove_mask, eliminations):
                    return False
            if eliminations:
                pattern_cells = [_cell_label(cells[pos]) for pos in _iter_bits(positions_mask)]
                _record_step(state, log, step_counter, "Naked Pair", eliminations, pattern_cells, start_ms)
                return True
    return False


def apply_naked_triples(
    state: SudokuState,
    log: List[dict],
    step_counter: List[int],
    time_budget_ms: int = 170,
) -> bool:
    start_ms = now_ms()
    for unit in UNITS:
        if now_ms() - start_ms > time_budget_ms:
            break
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 3:
            continue
        for positions_mask, digits_mask in _naked_triple_patterns(masks):
            eliminations: List[dict] = []
            for pos, cell in enumerate(cells):
                if (positions_mask >> pos) & 1:
                    continue
                remove_mask = state.cand[cell] & digits_mask
                if not remove_mask:
                    continue
                if not _eliminate_mask(state, cell, remove_mask, eliminations):
                    return False
            if eliminations:
                pattern_cells = [_cell_label(cells[pos]) for pos in _iter_bits(positions_mask)]
                _record_step(state, log, step_counter, "Naked Triple", eliminations, pattern_cells, start_ms)
                return True
    return False


def count_hidden_pairs(state: SudokuState) -> int:
    total = 0
    for unit in UNITS:
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 2:
            continue
        for positions_mask, allowed_mask in _hidden_pair_patterns(masks):
            if any(state.cand[cells[pos]] & ~allowed_mask for pos in _iter_bits(positions_mask)):
                total += 1
    return total


def count_hidden_triples(state: SudokuState) -> int:
    total = 0
    for unit in UNITS:
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 3:
            continue
        for positions_mask, allowed_mask in _hidden_triple_patterns(masks):
            if any(state.cand[cells[pos]] & ~allowed_mask for pos in _iter_bits(positions_mask)):
                total += 1
    return total


def count_naked_pairs(state: SudokuState) -> int:
    total = 0
    for unit in UNITS:
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 2:
            continue
        for positions_mask, digits_mask in _naked_pair_patterns(masks):
            if any(
                (state.cand[cells[pos]] & digits_mask)
                for pos in range(len(cells))
                if not ((positions_mask >> pos) & 1)
            ):
                total += 1
    return total


def count_naked_triples(state: SudokuState) -> int:
    total = 0
    for unit in UNITS:
        cells, masks = _unsolved_snapshot(state, unit)
        if len(cells) < 3:
            continue
        for positions_mask, digits_mask in _naked_triple_patterns(masks):
            if any(
                (state.cand[cells[pos]] & digits_mask)
                for pos in range(len(cells))
                if not ((positions_mask >> pos) & 1)
            ):
                total += 1
    return total


def scan_medium_features(state: SudokuState) -> Dict[str, int]:
    return {
        "hidden_pairs": count_hidden_pairs(state),
        "naked_pairs": count_naked_pairs(state),
        "hidden_triples": count_hidden_triples(state),
        "naked_triples": count_naked_triples(state),
    }


__all__ = [
    "apply_hidden_pairs",
    "apply_hidden_triples",
    "apply_naked_pairs",
    "apply_naked_triples",
    "assert_consistency",
    "count_hidden_pairs",
    "count_hidden_triples",
    "count_naked_pairs",
    "count_naked_triples",
    "scan_medium_features",
    "medium_features_for_grid",
]


def medium_features_for_grid(grid: Sequence[int]) -> Dict[str, int]:
    """Build a transient state for ``grid`` and return medium feature counts."""
    state = SudokuState(list(grid), telemetry=Telemetry())
    return scan_medium_features(state)
