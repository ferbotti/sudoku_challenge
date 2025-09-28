from __future__ import annotations

from collections import deque
from typing import Deque, List, Optional, Tuple

from vibe_sudoku.core.bitmask import (
    ALL_MASK,
    BIT,
    BIT_TO_DIGIT,
    popcount,
)
from vibe_sudoku.core.grid import CELL_UNITS_IDX, I_TO_RC, PEERS, UNITS
from vibe_sudoku.core.types import Telemetry
from vibe_sudoku.core.utils import i_to_rc, now_ms

DELTA_CAND = 0
DELTA_UNIT = 1
DELTA_ASSIGN = 2

SingleEvent = Tuple[int, int, str]


def _iter_digit_indexes(mask: int):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


class SudokuState:
    __slots__ = (
        "grid",
        "cand",
        "row_mask",
        "col_mask",
        "box_mask",
        "unit_counts",
        "remaining_zeros",
        "singles_queue",
        "delta_stack",
        "telemetry",
    )

    def __init__(
        self,
        grid: Optional[List[int]] = None,
        telemetry: Optional[Telemetry] = None,
    ):
        self.grid = [0] * 81 if grid is None else list(grid)
        self.cand = [ALL_MASK] * 81
        self.row_mask = [0] * 9
        self.col_mask = [0] * 9
        self.box_mask = [0] * 9
        self.unit_counts = [[0] * 9 for _ in range(27)]
        self.singles_queue: Deque[SingleEvent] = deque()
        self.delta_stack: List[Tuple[int, ...]] = []
        self.telemetry = telemetry if telemetry is not None else Telemetry()
        self.remaining_zeros = 81

        self._init_state()

    # ---------- Initialisation helpers ----------

    def _init_state(self) -> None:
        zeros = 0
        for i, val in enumerate(self.grid):
            r, c = I_TO_RC[i]
            b = (r // 3) * 3 + (c // 3)
            if val:
                bit = BIT[val - 1]
                self.row_mask[r] |= bit
                self.col_mask[c] |= bit
                self.box_mask[b] |= bit
            else:
                zeros += 1
        self.remaining_zeros = zeros

        for i, val in enumerate(self.grid):
            if val:
                self.cand[i] = 0
            else:
                r, c = I_TO_RC[i]
                b = (r // 3) * 3 + (c // 3)
                mask = ALL_MASK & ~(self.row_mask[r] | self.col_mask[c] | self.box_mask[b])
                self.cand[i] = mask

        for unit in self.unit_counts:
            for d in range(9):
                unit[d] = 0

        for i, mask in enumerate(self.cand):
            if mask:
                r_u, c_u, b_u = CELL_UNITS_IDX[i]
                for digit_idx in _iter_digit_indexes(mask):
                    self.unit_counts[r_u][digit_idx] += 1
                    self.unit_counts[c_u][digit_idx] += 1
                    self.unit_counts[b_u][digit_idx] += 1

        self._seed_initial_singles()

    def _seed_initial_singles(self) -> None:
        self.singles_queue.clear()
        for i, mask in enumerate(self.cand):
            if mask and mask & (mask - 1) == 0:
                self.singles_queue.append((i, BIT_TO_DIGIT[mask], "Naked Single"))

        for unit_idx, unit in enumerate(UNITS):
            counts = self.unit_counts[unit_idx]
            for digit_idx, count in enumerate(counts):
                if count == 1:
                    cell = self._find_hidden_single_candidate(unit, digit_idx)
                    if cell is not None:
                        self.singles_queue.append((cell, digit_idx + 1, "Hidden Single"))

    # ---------- Internal utilities ----------

    def _find_hidden_single_candidate(self, unit: List[int], digit_idx: int) -> Optional[int]:
        bit = BIT[digit_idx]
        for cell in unit:
            if self.grid[cell] == 0 and (self.cand[cell] & bit):
                return cell
        return None

    def _update_unit_count(self, unit_idx: int, digit_idx: int, new_value: int) -> None:
        prev = self.unit_counts[unit_idx][digit_idx]
        if prev == new_value:
            return
        self.delta_stack.append((DELTA_UNIT, unit_idx, digit_idx, prev))
        self.unit_counts[unit_idx][digit_idx] = new_value

    def _push_cand_change(self, cell: int, prev: int, new: int) -> None:
        if prev == new:
            return
        self.delta_stack.append((DELTA_CAND, cell, prev))
        self.cand[cell] = new

        r_u, c_u, b_u = CELL_UNITS_IDX[cell]
        removed = prev & ~new
        added = new & ~prev

        if removed:
            for digit_idx in _iter_digit_indexes(removed):
                self._update_unit_count(r_u, digit_idx, self.unit_counts[r_u][digit_idx] - 1)
                self._update_unit_count(c_u, digit_idx, self.unit_counts[c_u][digit_idx] - 1)
                self._update_unit_count(b_u, digit_idx, self.unit_counts[b_u][digit_idx] - 1)

        if added:
            for digit_idx in _iter_digit_indexes(added):
                self._update_unit_count(r_u, digit_idx, self.unit_counts[r_u][digit_idx] + 1)
                self._update_unit_count(c_u, digit_idx, self.unit_counts[c_u][digit_idx] + 1)
                self._update_unit_count(b_u, digit_idx, self.unit_counts[b_u][digit_idx] + 1)

    def _truncate_queue(self, new_length: int) -> None:
        while len(self.singles_queue) > new_length:
            self.singles_queue.pop()

    # ---------- Undo handling ----------

    def undo(self, to_index: int) -> None:
        while len(self.delta_stack) > to_index:
            entry = self.delta_stack.pop()
            kind = entry[0]
            if kind == DELTA_CAND:
                _, cell, prev_mask = entry
                self.cand[cell] = prev_mask
            elif kind == DELTA_UNIT:
                _, unit_idx, digit_idx, prev_count = entry
                self.unit_counts[unit_idx][digit_idx] = prev_count
            elif kind == DELTA_ASSIGN:
                _, cell, digit = entry
                r, c = I_TO_RC[cell]
                b = (r // 3) * 3 + (c // 3)
                bit = BIT[digit - 1]
                self.grid[cell] = 0
                self.row_mask[r] &= ~bit
                self.col_mask[c] &= ~bit
                self.box_mask[b] &= ~bit
                self.remaining_zeros += 1
            else:
                raise ValueError(f"Unknown delta kind: {kind}")

    # ---------- Core operations ----------

    def eliminate(self, cell: int, digit: int) -> bool:
        if self.grid[cell] != 0:
            return True

        snapshot = len(self.delta_stack)
        queue_checkpoint = len(self.singles_queue)

        self.telemetry.propagations += 1
        bit = BIT[digit - 1]
        mask = self.cand[cell]

        if mask == 0:
            return True
        if not (mask & bit):
            return True

        new_mask = mask & ~bit
        self._push_cand_change(cell, mask, new_mask)
        self.telemetry.eliminations += 1

        if new_mask == 0:
            self.undo(snapshot)
            self._truncate_queue(queue_checkpoint)
            return False

        if new_mask & (new_mask - 1) == 0:
            self.singles_queue.append((cell, BIT_TO_DIGIT[new_mask], "Naked Single"))

        r_u, c_u, b_u = CELL_UNITS_IDX[cell]
        for unit_idx in (r_u, c_u, b_u):
            if self.unit_counts[unit_idx][digit - 1] == 1:
                target = self._find_hidden_single_candidate(UNITS[unit_idx], digit - 1)
                if target is not None:
                    self.singles_queue.append((target, digit, "Hidden Single"))

        return True

    def assign(self, cell: int, digit: int, technique_label: Optional[str] = None) -> bool:
        if self.grid[cell] != 0:
            return self.grid[cell] == digit

        snapshot = len(self.delta_stack)
        queue_checkpoint = len(self.singles_queue)

        bit = BIT[digit - 1]
        r, c = I_TO_RC[cell]
        b = (r // 3) * 3 + (c // 3)

        if (self.row_mask[r] & bit) or (self.col_mask[c] & bit) or (self.box_mask[b] & bit):
            return False

        self.delta_stack.append((DELTA_ASSIGN, cell, digit))
        self.grid[cell] = digit
        self.row_mask[r] |= bit
        self.col_mask[c] |= bit
        self.box_mask[b] |= bit
        self.remaining_zeros -= 1

        prev_mask = self.cand[cell]
        self._push_cand_change(cell, prev_mask, 0)
        self.telemetry.placements += 1

        for peer in PEERS[cell]:
            if not self.eliminate(peer, digit):
                self.undo(snapshot)
                self._truncate_queue(queue_checkpoint)
                return False

        if technique_label:
            self.singles_queue.append((cell, digit, technique_label))

        return True

    # ---------- Search helpers ----------

    def is_solved(self) -> bool:
        return self.remaining_zeros == 0

    def find_mrv_cell(self) -> Optional[int]:
        best_cell = None
        best_count = 10
        for idx, val in enumerate(self.grid):
            if val == 0:
                mask = self.cand[idx]
                count = popcount(mask)
                if count < best_count:
                    best_count = count
                    best_cell = idx
                    if count == 1:
                        break
        return best_cell

    # ---------- Singles processing ----------

    def process_singles_queue(
        self,
        log: List[dict],
        step_counter: List[int],
        time_budget_ms: int = 200,
    ) -> bool:
        if not self.singles_queue:
            return False

        t0 = now_ms()
        progressed = False

        while self.singles_queue:
            cell, digit, technique = self.singles_queue.popleft()

            if self.grid[cell] != 0:
                continue
            if not (self.cand[cell] & BIT[digit - 1]):
                continue

            snapshot = len(self.delta_stack)
            queue_checkpoint = len(self.singles_queue)
            start = now_ms()
            ok = self.assign(cell, digit)
            duration = max(1, now_ms() - start)

            if not ok:
                self.undo(snapshot)
                self._truncate_queue(queue_checkpoint)
                return False

            step_counter[0] += 1
            r, c = i_to_rc(cell)
            log.append(
                {
                    "step": step_counter[0],
                    "technique": technique,
                    "placements": [{"cell": f"r{r + 1}c{c + 1}", "value": digit}],
                    "eliminations": [],
                    "state": {
                        "remaining_zeros": self.remaining_zeros,
                        "singles_in_queue": len(self.singles_queue),
                    },
                    "duration_ms": duration,
                }
            )
            progressed = True

            if now_ms() - t0 > time_budget_ms:
                break

        return progressed

