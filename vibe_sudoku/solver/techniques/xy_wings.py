from __future__ import annotations

from typing import List, Set, Tuple, Optional
from vibe_sudoku.core.bitmask import BIT
from vibe_sudoku.solver.state import SudokuState

TECH_NAME_XY = "XY-Wing"
TECH_NAME_XYZ = "XYZ-Wing"

def _peers(idx: int) -> Set[int]:
    r, c = divmod(idx, 9)
    peers: Set[int] = set()
    # row and col
    for k in range(9):
        peers.add(r*9 + k)
        peers.add(k*9 + c)
    # block
    br, bc = (r//3)*3, (c//3)*3
    for rr in range(br, br+3):
        for cc in range(bc, bc+3):
            peers.add(rr*9 + cc)
    peers.discard(idx)
    return peers

def _bits_to_digits(mask: int) -> List[int]:
    return [d+1 for d in range(9) if (mask & BIT[d]) != 0]

def _digits_to_mask(digs: List[int]) -> int:
    m = 0
    for d in digs:
        m |= BIT[d-1]
    return m

def _has_exact_digits(mask: int, digs: List[int]) -> bool:
    return mask == _digits_to_mask(digs)

def _contains_exact_two(mask: int) -> bool:
    return bin(mask).count("1") == 2

def _contains_exact_three(mask: int) -> bool:
    return bin(mask).count("1") == 3

def apply_xy_wing(state: SudokuState, log: List[dict], step: List[int]) -> bool:
    """Find and apply one XY-Wing elimination.
    Returns True if any elimination was made.
    This implementation searches classic pivot P with two pincers U,V.
    """
    cand = state.cand
    # Collect bivalue cells
    bivals = [i for i, m in enumerate(cand) if _contains_exact_two(m)]
    if not bivals:
        return False

    made = False
    for p in bivals:
        digs = _bits_to_digits(cand[p])
        a, b = digs[0], digs[1]
        peers_p = _peers(p)

        # find U with {a, c} and V with {b, c}
        for c in range(1, 10):
            if c in (a, b):
                continue
            a_mask = _digits_to_mask([a, c])
            b_mask = _digits_to_mask([b, c])
            U = [u for u in peers_p if cand[u] == a_mask]
            if not U:
                continue
            V = [v for v in peers_p if cand[v] == b_mask]
            if not V:
                continue

            # Try pairs (u, v)
            for u in U:
                for v in V:
                    # Eliminate c from intersection of peers(u) & peers(v), excluding p,u,v
                    inter = (_peers(u) & _peers(v)) - {p, u, v}
                    bit_c = BIT[c-1]
                    targets = [t for t in inter if (cand[t] & bit_c) != 0]
                    if not targets:
                        continue
                    # Apply eliminations
                    for t in targets:
                        cand[t] &= ~bit_c
                    made = True
                    log.append({
                        "step": step[0],
                        "technique": TECH_NAME_XY,
                        "pivot": p, "pincer_u": u, "pincer_v": v,
                        "digit": c, "elims": targets,
                    })
                    step[0] += 1
                    return True  # one per call
    return made

def apply_xyz_wing(state: SudokuState, log: List[dict], step: List[int]) -> bool:
    """Find and apply one XYZ-Wing elimination (restricted safe form).
    We search for pivot P with exactly 3 candidates {x,y,z}.
    We look for two pincers U (same row/block) with {x,y} and V (same col/block) with {x,z},
    both seeing P. We eliminate x from cells that see P, U and V (i.e., intersection).
    To keep things safe/deterministic, we additionally require U and V to be in the same 3x3 block as P.
    """
    cand = state.cand
    tri = [i for i,m in enumerate(cand) if _contains_exact_three(m)]
    if not tri:
        return False

    for p in tri:
        digs = _bits_to_digits(cand[p])
        x, y, z = digs[0], digs[1], digs[2]
        peers_p = _peers(p)
        # Require both pincers inside the same block as pivot for safer elimination scope
        br, bc = (p//9)//3*3, (p%9)//3*3
        block_cells = {rr*9+cc for rr in range(br, br+3) for cc in range(bc, bc+3)}

        # Candidates for U: {x,y} in same row as P and within block
        row = p//9
        col = p%9
        mask_xy = _digits_to_mask([x,y])
        mask_xz = _digits_to_mask([x,z])

        U_list = [i for i in range(row*9, row*9+9) if i in block_cells and cand[i] == mask_xy and i != p]
        V_list = [i for i in range(col, 81, 9) if i in block_cells and cand[i] == mask_xz and i != p]

        if not U_list or not V_list:
            continue

        # Eliminate x from cells that see all three (intersection of peers sets)
        bit_x = BIT[x-1]
        for u in U_list:
            for v in V_list:
                inter = _peers(p) & _peers(u) & _peers(v)
                inter -= {p,u,v}
                targets = [t for t in inter if (cand[t] & bit_x) != 0]
                if not targets:
                    continue
                for t in targets:
                    cand[t] &= ~bit_x
                log.append({
                    "step": step[0],
                    "technique": TECH_NAME_XYZ,
                    "pivot": p, "pincer_u": u, "pincer_v": v,
                    "digit": x, "elims": targets,
                })
                step[0] += 1
                return True
    return False