from __future__ import annotations

from collections import deque
from typing import Dict, List, Optional, Set, Tuple
from itertools import combinations

from vibe_sudoku.core.bitmask import BIT, DIGITS, mask_to_digits
from vibe_sudoku.core.grid import PEERS, UNITS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState
from ..aic import AICEngine, AICConfig

def apply_aic_coloring(state: SudokuState, log: List[dict], step_counter: List[int], long_chain_only: bool, time_budget_ms: int = 220) -> bool:

    """

    Simple Coloring / AIC (Alternating Inference Chains) on single digits.

    We build strong-link graph for each digit (units where the digit occurs exactly twice).

    Then color connected components with two colors. Two classic inferences:

      - If two same-colored nodes appear in the same unit => that color is false for all => eliminate all those colored nodes.

      - If a cell sees both colors (i.e., peers include nodes from both colors) => digit can be eliminated there.

    We log an AIC-Chain step when eliminations happen.

    If long_chain_only=True, we only accept/log if the colored component used (inferred chain) exceeds 5 edges.

    """

    t0 = now_ms()

    progressed = False

    for d in DIGITS:

        bitd = BIT[d-1]

        # Build strong-link adjacency list for nodes = cells that contain candidate d

        nodes = [i for i in range(81) if state.grid[i] == 0 and (state.cand[i] & bitd)]

        if len(nodes) < 2:

            continue

        # Strong links: for each unit where digit appears exactly twice → connect those two cells

        adj: Dict[int, Set[int]] = {i: set() for i in nodes}

        for u_idx, unit in enumerate(UNITS):

            cells = [i for i in unit if i in nodes]

            if len(cells) == 2:

                a, b = cells

                adj[a].add(b)

                adj[b].add(a)

        # Color connected components

        visited = set()

        for start in nodes:

            if start in visited:

                continue

            # BFS two-coloring

            color: Dict[int, int] = {}  # 0 or 1

            parent: Dict[int, Optional[int]] = {}

            q = [start]

            color[start] = 0

            parent[start] = None

            visited.add(start)

            comp = [start]

            while q:

                cur = q.pop(0)

                for nb in adj[cur]:

                    if nb not in color:

                        color[nb] = 1 - color[cur]

                        parent[nb] = cur

                        q.append(nb)

                        visited.add(nb)

                        comp.append(nb)

            if len(comp) < 2:

                continue

            # Count edges in this colored component (undirected): sum of degrees/2

            edge_count = sum(len(adj[i]) for i in comp) // 2

            # AIC long-chain gating if required

            if long_chain_only and edge_count <= 5:

                continue

            # Rule 1: Same color conflict in a unit → eliminate that color everywhere in comp

            eliminated_any = False

            elim_list = []

            for u_idx, unit in enumerate(UNITS):

                # gather colored nodes of this comp in this unit

                col_nodes = [i for i in unit if i in comp]

                if not col_nodes:

                    continue

                by_col = {0: [], 1: []}

                for i in col_nodes:

                    by_col[color[i]].append(i)

                # if any color appears twice in the same unit → eliminate that color entirely

                for colv, arr in by_col.items():

                    if len(arr) >= 2:

                        # eliminate d from all nodes of this color in the component

                        for i in comp:

                            if color[i] == colv and (state.cand[i] & bitd):

                                if not state.eliminate(i, d):

                                    return False

                                eliminated_any = True

                                elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": d})

            # Rule 2: Color trap — any uncolored cell seeing both colors → eliminate d there

            if not eliminated_any:

                for i in range(81):

                    if state.grid[i] != 0 or not (state.cand[i] & bitd) or i in comp:

                        continue

                    sees_color = set()

                    for p in PEERS[i]:

                        if p in comp:

                            sees_color.add(color[p])

                            if len(sees_color) == 2:

                                if not state.eliminate(i, d):

                                    return False

                                eliminated_any = True

                                elim_list.append({"cell": f"r{i_to_rc(i)[0]+1}c{i_to_rc(i)[1]+1}", "digit": d})

                                break

            if eliminated_any:

                progressed = True

                step_counter[0] += 1

                log.append({

                    "step": step_counter[0],

                    "technique": "AIC-Chain",

                    "reasoning_chain_len": edge_count,

                    "chain": [],  # compact omitted; UI can reconstruct if needed

                    "conclusion": "elimination",

                    "placements": [],

                    "eliminations": elim_list,

                    "state": {"remaining_zeros": state.remaining_zeros, "singles_in_queue": len(state.singles_queue)},

                    "duration_ms": max(1, now_ms() - t0)

                })

                if now_ms() - t0 > time_budget_ms:

                    return True

        if now_ms() - t0 > time_budget_ms:
            return progressed
        # If coloring didn't progress, try AIC family wrappers
    if not progressed:
        if apply_skyscraper(state, log, step_counter):
            return True
        if apply_two_string_kite(state, log, step_counter):
            return True
        if apply_w_wing(state, log, step_counter):
            return True
        if apply_als_x(state, log, step_counter):
            return True
        return progressed

# =========================
# AIC family wrappers (Skyscraper / 2-String Kite / W-Wing)
# =========================

def _run_aic_pattern(state: SudokuState, log: List[dict], step_counter: List[int],
                     tech_name: str, cfg: AICConfig) -> bool:
    """Runs the generic AIC engine with a specific config; applies any eliminations and logs them under tech_name.
    Returns True if any elimination was applied."""
    engine = AICEngine(cfg)
    elims, chain_logs = engine.find_eliminations(state, telemetry=state.telemetry)
    if not elims:
        return False

    # Apply eliminations (dedup by cell,digit)
    applied: List[Tuple[int,int]] = []
    for cell, d in elims:
        if state.eliminate(cell, d):
            applied.append((cell, d))

    if not applied:
        return False

    # Prepare logging; pick the first chain for brevity
    # (AIC engine may produce multiple; UI can request re-run for more detail if needed)
    chain = chain_logs[0].chain if chain_logs else []

    step_counter[0] += 1
    entry = {
        "step": step_counter[0],
        "technique": tech_name,
        "digit": applied[0][1] if applied else None,
        "chain": chain,
        "eliminations": [{
            "cell": c,
            "coord": f"r{i_to_rc(c)[0]+1}c{i_to_rc(c)[1]+1}",
            "digit": d
        } for (c,d) in applied],
        "time_ms": chain_logs[0].time_ms if chain_logs else 0,
        "nodes_expanded": chain_logs[0].nodes_expanded if chain_logs else 0,
    }
    log.append(entry)
    return True


def apply_skyscraper(state: SudokuState, log: List[dict], step_counter: List[int]) -> bool:
    """Skyscraper via AIC: prefer unit-group strong links only."""
    cfg = AICConfig(max_depth=8, max_nodes=4000, time_budget_ms=25, enable_cell_groups=False, enable_unit_groups=True)
    return _run_aic_pattern(state, log, step_counter, "Skyscraper", cfg)


def apply_two_string_kite(state: SudokuState, log: List[dict], step_counter: List[int]) -> bool:
    """Two-String Kite via AIC: unit-group strong links, short chains."""
    cfg = AICConfig(max_depth=6, max_nodes=3000, time_budget_ms=20, enable_cell_groups=False, enable_unit_groups=True)
    return _run_aic_pattern(state, log, step_counter, "Two-String Kite", cfg)


def apply_w_wing(state: SudokuState, log: List[dict], step_counter: List[int]) -> bool:
    """W-Wing via AIC: favor cell bivalue strong links; disable unit-group strong links."""
    cfg = AICConfig(max_depth=8, max_nodes=4000, time_budget_ms=25, enable_cell_groups=True, enable_unit_groups=False)
    return _run_aic_pattern(state, log, step_counter, "W-Wing", cfg)


# =========================
# ALS core + ALS-X (safe variant)
# =========================

class _ALS:
    __slots__ = ("unit_kind","unit_idx","cells","mask","by_digit")
    def __init__(self, unit_kind: str, unit_idx: int, cells: List[int], mask: int, by_digit: Dict[int, List[int]]):
        self.unit_kind = unit_kind  # "row" | "col" | "box"
        self.unit_idx = unit_idx
        self.cells = cells
        self.mask = mask
        self.by_digit = by_digit  # digit -> cells (subset of self.cells)


def _als_enumerate_in_unit(state: SudokuState, unit_cells: List[int], unit_kind: str, unit_idx: int, max_size: int = 4) -> List[_ALS]:
    """Enumerate ALS in a single house: choose subset of cells (size s), union of candidates has popcount s+1."""
    als_list: List[_ALS] = []
    empties = [i for i in unit_cells if state.grid[i] == 0 and state.cand[i] != 0]
    # Precompute candidates per cell
    cand = {i: state.cand[i] for i in empties}
    # Limit combinations to s in [2..max_size]
    for s in range(2, min(max_size, len(empties)) + 1):
        for cells in combinations(empties, s):
            mask = 0
            for i in cells:
                mask |= cand[i]
            # s+1 distinct digits
            if mask == 0 or mask.bit_count() != s + 1:
                continue
            # Build by_digit map
            by_digit: Dict[int, List[int]] = {}
            for d in range(1, 10):
                bit = BIT[d - 1]
                if mask & bit:
                    pos = [i for i in cells if cand[i] & bit]
                    if pos:
                        by_digit[d] = pos
            als_list.append(_ALS(unit_kind, unit_idx, list(cells), mask, by_digit))
    return als_list


def _als_all(state: SudokuState, max_size: int = 4) -> List[_ALS]:
    """Enumerate ALS across all houses (rows, cols, boxes)."""
    als: List[_ALS] = []
    # rows 0..8
    for r in range(9):
        unit = [r*9 + c for c in range(9)]
        als.extend(_als_enumerate_in_unit(state, unit, "row", r, max_size))
    # cols 0..8
    for c in range(9):
        unit = [r*9 + c for r in range(9)]
        als.extend(_als_enumerate_in_unit(state, unit, "col", c, max_size))
    # boxes 0..8
    for b in range(9):
        br, bc = (b//3)*3, (b%3)*3
        unit = [ (br+dr)*9 + (bc+dc) for dr in range(3) for dc in range(3) ]
        als.extend(_als_enumerate_in_unit(state, unit, "box", b, max_size))
    return als


def _rcc_house(cells_a: List[int], cells_b: List[int]) -> Optional[Tuple[str,int]]:
    """Return a single house (row/col/box) that contains ALL cells in cells_a ∪ cells_b, else None."""
    if not cells_a or not cells_b:
        return None
    rows = { i//9 for i in (cells_a + cells_b) }
    if len(rows) == 1:
        return ("row", next(iter(rows)))
    cols = { i%9 for i in (cells_a + cells_b) }
    if len(cols) == 1:
        return ("col", next(iter(cols)))
    boxes = { (i//9)//3*3 + (i%9)//3 for i in (cells_a + cells_b) }
    if len(boxes) == 1:
        return ("box", next(iter(boxes)))
    return None


def _house_cells(kind: str, idx: int) -> List[int]:
    if kind == "row":
        return [idx*9 + c for c in range(9)]
    if kind == "col":
        return [r*9 + idx for r in range(9)]
    # box
    br, bc = (idx//3)*3, (idx%3)*3
    return [ (br+dr)*9 + (bc+dc) for dr in range(3) for dc in range(3) ]


def apply_als_x(state: SudokuState, log: List[dict], step_counter: List[int], time_budget_ms: int = 180) -> bool:
    """
    ALS-X (safe RCC-in-house variant):
      - Find two disjoint ALS A,B sharing a digit z.
      - If all z-positions from A and B lie in a single house H (row/col/box), eliminate z from any other cell in H
        not belonging to A∪B.
    """
    t0 = now_ms()
    als_list = _als_all(state, max_size=4)
    # Make pairs
    n = len(als_list)
    for i in range(n):
        A = als_list[i]
        for j in range(i+1, n):
            if now_ms() - t0 > time_budget_ms:
                return False
            B = als_list[j]
            # Disjoint cells
            if set(A.cells) & set(B.cells):
                continue
            common_mask = A.mask & B.mask
            # Require exactly one common digit (ALS-X)
            common_digits = [d for d in range(1,10) if common_mask & BIT[d-1]]
            if len(common_digits) != 1:
                continue
            z = common_digits[0]
            cells_a = A.by_digit.get(z, [])
            cells_b = B.by_digit.get(z, [])
            if not cells_a or not cells_b:
                continue
            # RCC must be confined to a single house
            rcc = _rcc_house(cells_a, cells_b)
            if not rcc:
                continue
            kind, idx = rcc
            # Eliminate z from other cells in that house, excluding A and B cells
            elim = []
            for cell in _house_cells(kind, idx):
                if (cell not in A.cells) and (cell not in B.cells) and state.grid[cell] == 0:
                    if state.cand[cell] & BIT[z-1]:
                        if not state.eliminate(cell, z):
                            return False
                        r,c = i_to_rc(cell)
                        elim.append({"cell": f"r{r+1}c{c+1}", "digit": z})
            if elim:
                step_counter[0] += 1
                entry = {
                    "step": step_counter[0],
                    "technique": "ALS-X",
                    "digit": z,
                    "als_A": {"unit": f"{A.unit_kind}{A.unit_idx+1}", "cells": [f"r{(i//9)+1}c{(i%9)+1}" for i in A.cells]},
                    "als_B": {"unit": f"{B.unit_kind}{B.unit_idx+1}", "cells": [f"r{(i//9)+1}c{(i%9)+1}" for i in B.cells]},
                    "rcc_house": f"{kind}{idx+1}",
                    "eliminations": elim,
                    "time_ms": now_ms() - t0,
                }
                log.append(entry)
                return True
    return False
