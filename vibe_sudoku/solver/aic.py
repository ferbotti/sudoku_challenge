
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Iterable, Deque, Set
from collections import deque, defaultdict
import time

from vibe_sudoku.core.grid import UNITS, CELL_UNITS_IDX, I_TO_RC, PEERS
from vibe_sudoku.core.bitmask import BIT, popcount
from vibe_sudoku.core.types import Telemetry
from .state import SudokuState

# ------------------------------
# Public config & logger
# ------------------------------

@dataclass(slots=True)
class AICConfig:
    max_depth: int = 14               # maximum chain length (edges)
    max_nodes: int = 20_000           # node visit budget
    time_budget_ms: int = 30          # per-digit per-search budget
    enable_cell_groups: bool = True   # strong links between the two candidates inside a cell (if exactly two)
    enable_unit_groups: bool = True   # strong links between the two positions of a digit in a unit (if exactly two)


@dataclass(slots=True)
class AICLogEntry:
    tech: str
    digit: int
    chain: List[str]
    elim: Optional[Tuple[int,int]]  # (cell, digit) or None
    time_ms: int
    nodes_expanded: int


# ------------------------------
# Core types
# ------------------------------

@dataclass(frozen=True, slots=True)
class Literal:
    """Represents 'candidate (cell,digit) is TRUE' when polarity=True, or FALSE when polarity=False."""
    cell: int
    digit: int
    polarity: bool  # True => candidate asserted; False => candidate negated

    def key(self) -> Tuple[int,int,bool]:
        return (self.cell, self.digit, self.polarity)

    def opp(self) -> "Literal":
        return Literal(self.cell, self.digit, not self.polarity)

    def pretty(self) -> str:
        r, c = I_TO_RC[self.cell]
        sign = "" if self.polarity else "~"
        return f"{sign}r{r+1}c{c+1}={self.digit}"


class AICGraph:
    """Implicit alternating graph generator: from a literal we can step via strong or weak links, alternating."""
    def __init__(self, state: SudokuState, digit: int, cfg: AICConfig):
        self.state = state
        self.d = digit
        self.cfg = cfg

        # Precompute candidate cells for this digit per unit (row/col/box) and per cell for cell groups
        self.cells_with_d: List[int] = [i for i in range(81) if (state.grid[i] == 0 and (state.cand[i] & BIT[digit-1]))]

        # Per unit lists
        self.unit_pos: List[List[int]] = [[] for _ in range(27)]  # 0..8 rows, 9..17 cols, 18..26 boxes
        for i in self.cells_with_d:
            row_u, col_u, box_u = CELL_UNITS_IDX[i]
            self.unit_pos[row_u].append(i)
            self.unit_pos[col_u].append(i)
            self.unit_pos[box_u].append(i)

        # Cells with exactly two candidates (for cell-based strong link)
        self.two_cand_cells: List[int] = []
        for i in range(81):
            if state.grid[i] == 0 and popcount(state.cand[i]) == 2:
                self.two_cand_cells.append(i)

    # --- Edge generation ---
    def strong_neighbors(self, lit: Literal) -> Iterable[Literal]:
        """Strong links from lit: alternate on (cell,digit,polarity).
        Strong semantics:
          - In a unit for THIS digit: if exactly two places, they imply each other (¬A -> B and ¬B -> A). In the alternating model,
            strong edges connect between the two truth-literals when stepping from a FALSE literal.
          - In a cell: if exactly two digits in the cell, they imply each other (¬(cell=d1) -> (cell=d2)).
        We model this by returning neighbors whose polarity is True when current polarity is False (alternation)."""
        cell, d, pol = lit.cell, lit.digit, lit.polarity
        # Only meaningful if we are at a FALSE literal (¬(cell=d)), then strong says "some other (cell'=d) is TRUE" or "(cell=d') is TRUE"
        if pol:
            return []  # From TRUE literal, we don't step via strong (alternation requires weak next)
        outs: List[Literal] = []
        if self.cfg.enable_unit_groups:
            row_u, col_u, box_u = CELL_UNITS_IDX[cell]
            for u in (row_u, col_u, box_u):
                poss = [i for i in self.unit_pos[u] if i != cell]
                if len(self.unit_pos[u]) == 2 and len(poss) == 1:
                    outs.append(Literal(poss[0], d, True))
        if self.cfg.enable_cell_groups:
            if cell in self.two_cand_cells:
                # Find the "other" digit in this cell
                mask = self.state.cand[cell]
                for dd in range(1, 10):
                    if dd == d:
                        continue
                    if mask & BIT[dd-1]:
                        # exactly two guaranteed by prefilter; any found here is a strong neighbor
                        outs.append(Literal(cell, dd, True))
        return outs

    def weak_neighbors(self, lit: Literal) -> Iterable[Literal]:
        """Weak links: cannot both be TRUE in the same house or cell.
        From a TRUE literal A, a weak step goes to another TRUE literal B that conflicts with A.
        From a FALSE literal, weak step doesn't make sense (we alternate strong after false)."""
        if not lit.polarity:
            return []
        outs: List[Literal] = []
        cell, d = lit.cell, lit.digit
        # Same unit, same digit -> all other candidates for this digit in those units are weak-linked
        row_u, col_u, box_u = CELL_UNITS_IDX[cell]
        for u in (row_u, col_u, box_u):
            for i in self.unit_pos[u]:
                if i != cell:
                    outs.append(Literal(i, d, True))
        # Same cell, different digit
        mask = self.state.cand[cell]
        for dd in range(1, 10):
            if dd != d and (mask & BIT[dd-1]):
                outs.append(Literal(cell, dd, True))
        return outs


# ------------------------------
# Engine
# ------------------------------

class AICEngine:
    """Generic AIC engine with bounded alternating BFS that supports group nodes implicitly."""
    def __init__(self, cfg: Optional[AICConfig] = None):
        self.cfg = cfg or AICConfig()

    def find_eliminations(self, state: SudokuState, telemetry: Optional[Telemetry]=None) -> Tuple[List[Tuple[int,int]], List[AICLogEntry]]:
        """Return (eliminations, logs). Each elimination is (cell, digit)."""
        logs: List[AICLogEntry] = []
        eliminations: Set[Tuple[int,int]] = set()
        tel = telemetry or Telemetry()
        tel.reset()

        start_all = time.perf_counter_ns()

        # For each digit 1..9, run bounded search
        for d in range(1, 10):
            graph = AICGraph(state, d, self.cfg)
            logs_d, elim_d = self._search_digit(graph, d, tel)
            logs.extend(logs_d)
            eliminations.update(elim_d)

        total_ms = int((time.perf_counter_ns() - start_all)/1e6)
        # We don't emit a top-level log; logs are per-chain.
        return sorted(eliminations), logs

    def _search_digit(self, graph: AICGraph, d: int, tel: Telemetry) -> Tuple[List[AICLogEntry], Set[Tuple[int,int]]]:
        logs: List[AICLogEntry] = []
        elim: Set[Tuple[int,int]] = set()
        t0 = time.perf_counter_ns()

        # Build starting frontier: TRUE literals for all candidates of digit d
        start_nodes = [Literal(cell=i, digit=d, polarity=True) for i in graph.cells_with_d]

        # Alternate BFS: TRUE -> weak -> TRUE -> weak ... with injections of FALSE via strong (False -> True edges)
        # We'll encode parity by storing (lit, expect_strong) where expect_strong indicates that next step should be 'strong'
        # We start from TRUE, so next step is weak.
        visited: Dict[Tuple[int,int,bool,bool], Tuple[Tuple[int,int,bool,bool], Literal]] = {}
        # key: (cell, digit, polarity, expect_strong)

        q: Deque[Tuple[Literal, bool]] = deque()
        for s in start_nodes:
            q.append((s, False))  # expect_strong=False means we will explore weak neighbors from TRUE
            visited[(s.cell, s.digit, s.polarity, False)] = ((s.cell, s.digit, s.polarity, False), s)

        max_depth = self.cfg.max_depth
        max_nodes = self.cfg.max_nodes
        budget_ns = self.cfg.time_budget_ms * 1_000_000
        t_start = time.perf_counter_ns()

        while q:
            lit, expect_strong = q.popleft()
            tel.nodes_expanded += 1

            # time/budget guards
            if tel.nodes_expanded > max_nodes or (time.perf_counter_ns() - t_start) > budget_ns:
                break

            # Generate neighbors according to alternation
            neigh = graph.strong_neighbors(lit) if expect_strong else graph.weak_neighbors(lit)

            for nb in neigh:
                # Alternation flip
                next_expect_strong = not expect_strong

                # Depth control: reconstruct depth from visited chain length approximated by hops
                # We track depth as number of alternations encoded by how many times we've toggled expect_strong.
                # To keep it light, we don't store depth per node; instead, cap by nodes_expanded~max_nodes and time.
                key = (nb.cell, nb.digit, nb.polarity, next_expect_strong)
                if key in visited:
                    # If we found a contradiction type-1: same literal reached with different alternation parity,
                    # implying an odd-length alternating loop -> eliminate that candidate.
                    prev_key, _ = visited[key]
                    # To detect contradiction more clearly, we check if nb equals a seed and we're at expect_strong True,
                    # which means TRUE --weak--> ... --strong--> back to TRUE on same literal -> eliminate.
                    # Approximate: if nb.polarity is True and (nb.cell,nb.digit) appears earlier with opposite expect_strong.
                    pass  # handled below via explicit check
                else:
                    visited[key] = ((lit.cell, lit.digit, lit.polarity, expect_strong), lit)
                    q.append((nb, next_expect_strong))

                # Type‑1 elimination detection (loop to same literal with odd parity)
                if nb.polarity and (nb.cell, nb.digit) == (lit.cell, lit.digit) and expect_strong is True:
                    # We traversed TRUE --weak--> ... --strong--> TRUE on the same literal -> eliminate that literal
                    elim.add((nb.cell, nb.digit))
                    chain = self._reconstruct_chain(visited, (lit.cell, lit.digit, lit.polarity, expect_strong), (nb.cell, nb.digit, nb.polarity, next_expect_strong))
                    logs.append(self._mk_log(d, chain, (nb.cell, nb.digit), t0, tel))
                    if len(elim) > 64:  # arbitrary cap
                        return logs, elim

        return logs, elim

    def _reconstruct_chain(self, visited: Dict[Tuple[int,int,bool,bool], Tuple[Tuple[int,int,bool,bool], Literal]], start_key: Tuple[int,int,bool,bool], end_key: Tuple[int,int,bool,bool]) -> List[str]:
        # Walk back from end_key to start_key using predecessor pointers in 'visited'
        chain: List[Literal] = []
        cur = end_key
        seen_guard = 0
        while True:
            pred_key, pred_lit = visited.get(cur, (cur, Literal(cell=end_key[0], digit=end_key[1], polarity=end_key[2])))
            chain.append(pred_lit)
            if cur == pred_key or cur == start_key:
                break
            cur = pred_key
            seen_guard += 1
            if seen_guard > 2000:
                break
        chain_str = [lit.pretty() for lit in reversed(chain)]
        return chain_str

    def _mk_log(self, d: int, chain: List[str], elim: Tuple[int,int], t0_ns: int, tel: Telemetry) -> AICLogEntry:
        dt_ms = int((time.perf_counter_ns() - t0_ns)/1e6)
        return AICLogEntry(
            tech="AIC",
            digit=d,
            chain=chain,
            elim=elim,
            time_ms=dt_ms,
            nodes_expanded=tel.nodes_expanded,
        )
