from __future__ import annotations

from typing import List, Set, Tuple

RC_TO_I: dict[tuple[int, int], int] = {(r, c): r * 9 + c for r in range(9) for c in range(9)}
I_TO_RC: dict[int, tuple[int, int]] = {i: (i // 9, i % 9) for i in range(81)}

UNITS: List[List[int]] = []
ROW_UNITS: List[List[int]] = []
COL_UNITS: List[List[int]] = []
BOX_UNITS: List[List[int]] = []

for r in range(9):
    row = [RC_TO_I[(r, c)] for c in range(9)]
    ROW_UNITS.append(row)
    UNITS.append(row)

for c in range(9):
    col = [RC_TO_I[(r, c)] for r in range(9)]
    COL_UNITS.append(col)
    UNITS.append(col)

for br in range(3):
    for bc in range(3):
        box = [RC_TO_I[(r, c)] for r in range(br * 3, br * 3 + 3)
               for c in range(bc * 3, bc * 3 + 3)]
        BOX_UNITS.append(box)
        UNITS.append(box)

PEERS: List[Set[int]] = []
CELL_UNITS_IDX: List[Tuple[int, int, int]] = []
for i in range(81):
    r, c = I_TO_RC[i]
    row_u = r
    col_u = 9 + c
    box_u = 18 + (r // 3) * 3 + (c // 3)
    CELL_UNITS_IDX.append((row_u, col_u, box_u))
    peer_set = set(UNITS[row_u] + UNITS[col_u] + UNITS[box_u])
    peer_set.discard(i)
    PEERS.append(peer_set)


__all__ = [
    "RC_TO_I",
    "I_TO_RC",
    "UNITS",
    "ROW_UNITS",
    "COL_UNITS",
    "BOX_UNITS",
    "PEERS",
    "CELL_UNITS_IDX",
]
