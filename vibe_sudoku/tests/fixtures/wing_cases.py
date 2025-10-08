from __future__ import annotations

from typing import Tuple
try:
    from vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.core.bitmask import BIT
except ModuleNotFoundError:
    from vibe_sudoku.vibe_sudoku.solver.state import SudokuState
    from vibe_sudoku.vibe_sudoku.core.types import Telemetry
    from vibe_sudoku.vibe_sudoku.core.bitmask import BIT

def _bit(d: int) -> int:
    return BIT[d-1]

def _idx(r: int, c: int) -> int:
    return r*9 + c

def make_xy_wing_center() -> Tuple[SudokuState, dict]:
    """Pivot (4,4){3,7}; pincers (3,4){3,5} e (4,3){7,5}. Elimina 5 no bloco central."""
    st = SudokuState([0]*81, telemetry=Telemetry())
    st.cand = [0]*81  # 🔧 zera todos os candidatos

    b3, b5, b7 = _bit(3), _bit(5), _bit(7)

    # Pivot & pincers (exatamente esses bits)
    st.cand[_idx(4,4)] = (b3 | b7)
    st.cand[_idx(3,4)] = (b3 | b5)  # mesmo COL do pivô, dentro do bloco
    st.cand[_idx(4,3)] = (b7 | b5)  # mesma ROW do pivô, dentro do bloco

    # Marca o dígito 5 no restante do bloco central
    for rr in range(3,6):
        for cc in range(3,6):
            i = _idx(rr, cc)
            if i in (_idx(4,4), _idx(3,4), _idx(4,3)):
                continue
            st.cand[i] |= b5

    return st, {"type": "xy_wing_center", "elim_digit": 5, "pivot": _idx(4,4)}

def make_xyz_wing_center() -> Tuple[SudokuState, dict]:
    """Pivot (4,4){2,5,7}; pincers (4,3){2,5} e (3,4){2,7}. Elimina 2 no bloco central."""
    st = SudokuState([0]*81, telemetry=Telemetry())
    st.cand = [0]*81  # 🔧 zera todos os candidatos

    b2, b5, b7 = _bit(2), _bit(5), _bit(7)

    # Pivot & pincers
    st.cand[_idx(4,4)] = (b2 | b5 | b7)
    st.cand[_idx(4,3)] = (b2 | b5)
    st.cand[_idx(3,4)] = (b2 | b7)

    # Marca o dígito 2 no restante do bloco central
    for rr in range(3,6):
        for cc in range(3,6):
            i = _idx(rr, cc)
            if i in (_idx(4,4), _idx(4,3), _idx(3,4)):
                continue
            st.cand[i] |= b2

    return st, {"type": "xyz_wing_center", "elim_digit": 2, "pivot": _idx(4,4)}
