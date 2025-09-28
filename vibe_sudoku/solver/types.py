"""Solver-specific dataclasses and typing helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(slots=True)
class TechniqueStep:
    """Represents a single logged technique application."""
    step: int
    technique: str
    note: str | None = None


@dataclass(slots=True)
class SolveOutcome:
    """Aggregate result returned by the human solver."""
    solved: bool
    log: List[dict]
    rating_score: int
    highest_technique: str
    steps_first5_singles: int
    techniques_used: List[str] = field(default_factory=list)
    time_ms: int = 0
    logic_steps: int = 0
    step_budget: Optional[int] = None
    step_budget_hit: bool = False
    final_grid: Optional[List[int]] = None
    max_tech_rank: int = 0
    max_rank_technique: Optional[str] = None
    xwing_count: int = 0


@dataclass(slots=True)
class PreviewResult:
    """Summary returned by a limited preview solver burst."""
    progress: bool
    steps: int
    techniques_used: List[str] = field(default_factory=list)
    highest_technique: str = "Naked Single"
    budget_hit: bool = False


@dataclass(slots=True)
class TechniqueGateResult:
    """Represents the outcome of enforcing technique gating rules."""
    ok: bool
    reason: Optional[str] = None
    forbidden_tech: Optional[str] = None


__all__ = [
    "TechniqueStep",
    "SolveOutcome",
    "PreviewResult",
    "TechniqueGateResult",
]
