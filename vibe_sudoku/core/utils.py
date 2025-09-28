from __future__ import annotations

import random
import time
from typing import Callable, Tuple


def now_ms() -> int:
    """Return the current time in milliseconds."""
    return int(time.time() * 1000)


def splitmix64(x: int) -> int:
    """Deterministic 64-bit mix function used to derive RNG seeds."""
    z = (x + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9 & 0xFFFFFFFFFFFFFFFF
    z = (z ^ (z >> 27)) * 0x94D049BB133111EB & 0xFFFFFFFFFFFFFFFF
    return z ^ (z >> 31)


def seed_to_rngs(seed: int) -> Tuple[random.Random, random.Random]:
    """Create two independent RNG streams from one integer seed."""
    s1 = splitmix64(seed) & 0xFFFFFFFF
    s2 = splitmix64(seed ^ 0xA5A5A5A5) & 0xFFFFFFFF
    return random.Random(s1), random.Random(s2)


def log_phase(message: str, enabled: bool) -> None:
    """Emit a timestamped log line when ``enabled`` is true."""
    if not enabled:
        return
    ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    print(f"[{ts}] {message}", flush=True)


__all__ = [
    "now_ms",
    "splitmix64",
    "seed_to_rngs",
    "log_phase",
    "i_to_rc",
]


def i_to_rc(i: int) -> tuple[int, int]:
    """Return (row, col) tuple for linear index ``i``."""
    return divmod(i, 9)

