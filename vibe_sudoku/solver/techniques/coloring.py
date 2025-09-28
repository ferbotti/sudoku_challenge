from __future__ import annotations

from collections import deque
from typing import Dict, List, Optional, Set, Tuple

from vibe_sudoku.core.bitmask import BIT, DIGITS, mask_to_digits
from vibe_sudoku.core.grid import PEERS, UNITS
from vibe_sudoku.core.utils import i_to_rc, now_ms
from ..state import SudokuState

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

    return progressed


