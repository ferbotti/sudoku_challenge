"""Scoring helpers for the human solver."""

from __future__ import annotations

from typing import Dict, Tuple

TECH_WEIGHT: Dict[str, int] = {
    "Naked Single": 1,
    "Hidden Single": 1,
    "Box-Line Reduction": 2,
    "Naked Pair": 2,
    "Hidden Pair": 3,
    "Naked Triple": 2,
    "Hidden Triple": 2,
    "X-Wing": 4,
    "Finned X-Wing": 6,
    "Skyscraper": 5,
    "Two-String Kite": 5,
    "XY-Wing": 6,
    "XYZ-Wing": 6,
    "Unique Rectangle": 6,
    "BUG+1": 6,
    "AIC-Chain": 8,
    "ALS": 8,
    "TRUNCATED": 0,
}


def score_to_tag(score: int) -> Tuple[str, str]:
    if score <= 16:
        return "Easy", "E"
    if score <= 40:
        return "Medium", "M"
    if score <= 58:
        return "Hard", "H"
    return "Expert", "X"


__all__ = ["TECH_WEIGHT", "score_to_tag"]
