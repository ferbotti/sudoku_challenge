from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, List, Optional


@dataclass(slots=True)
class Telemetry:
    """Collects counters for solver and generator instrumentation."""
    nodes_expanded: int = 0
    propagations: int = 0
    eliminations: int = 0
    placements: int = 0

    def reset(self) -> None:
        self.nodes_expanded = 0
        self.propagations = 0
        self.eliminations = 0
        self.placements = 0


@dataclass(slots=True)
class PipelineResult:
    """Envelope containing the artefacts produced by a pipeline run."""
    grid: List[int]
    solution: List[int]
    log: List[dict]
    difficulty: str
    tag: str
    seed: int
    symmetry: str
    rating_score: int
    highest_technique: str
    techniques_required: List[str]
    nodes_expanded: int
    time_ms: int
    propagations: int
    elims: int
    placements: int


PipelineFactory = Callable[[str, int, str, int, int, Optional[int], Optional[Callable[[str], None]]], PipelineResult]

__all__ = [
    "Telemetry",
    "PipelineResult",
    "PipelineFactory",
]

