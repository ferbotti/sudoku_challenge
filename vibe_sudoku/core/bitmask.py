from __future__ import annotations

from typing import Iterable, List

DIGITS: range = range(1, 10)
ALL_MASK: int = (1 << 9) - 1  # 0b111111111 -> bits 0..8 correspond to digits 1..9
BIT: List[int] = [1 << (d - 1) for d in DIGITS]
BIT_TO_DIGIT: dict[int, int] = {1 << (d - 1): d for d in DIGITS}


def popcount(x: int) -> int:
    """Return the number of set bits in ``x``."""
    return x.bit_count()


def mask_to_digits(mask: int) -> List[int]:
    """Convert a candidate mask to the list of digit values it encodes."""
    return [d for d in DIGITS if mask & BIT[d - 1]]


def digits_to_mask(digits: Iterable[int]) -> int:
    """Pack digits into a candidate mask."""
    mask = 0
    for d in digits:
        mask |= BIT[d - 1]
    return mask


def only_digit_from_mask(mask: int) -> int:
    """Extract the sole digit encoded in a single-bit mask."""
    return BIT_TO_DIGIT[mask]


__all__ = [
    "DIGITS",
    "ALL_MASK",
    "BIT",
    "BIT_TO_DIGIT",
    "popcount",
    "mask_to_digits",
    "digits_to_mask",
    "only_digit_from_mask",
]
