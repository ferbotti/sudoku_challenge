from __future__ import annotations

from typing import Set

from vibe_sudoku.core.grid import I_TO_RC


def _index(row: int, col: int) -> int:
    return row * 9 + col


def symmetry_group(symmetry: str, i: int) -> Set[int]:
    """Return the set of indices to remove together for a given symmetry."""
    r, c = I_TO_RC[i]
    group: Set[int] = {i}

    if symmetry == "none":
        return group

    if symmetry == "rotational-180":
        group.add(_index(8 - r, 8 - c))
    elif symmetry == "rotational-90":
        group.update({
            _index(c, 8 - r),
            _index(8 - r, 8 - c),
            _index(8 - c, r),
        })
    elif symmetry == "mirror-horizontal":
        group.add(_index(8 - r, c))
    elif symmetry == "mirror-vertical":
        group.add(_index(r, 8 - c))
    elif symmetry == "diagonal":
        group.add(_index(c, r))
    elif symmetry == "cross":
        group.update({
            _index(c, r),
            _index(8 - r, 8 - c),
            _index(8 - c, 8 - r),
        })
    elif symmetry == "central":
        group.update({
            _index(r, 8 - c),
            _index(8 - r, c),
            _index(8 - r, 8 - c),
        })
    else:
        return group

    return group


__all__ = ["symmetry_group"]
