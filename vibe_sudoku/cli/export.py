
from __future__ import annotations

from typing import Any, Dict, List, Iterable, Mapping, Sequence
try:
    from dataclasses import asdict, is_dataclass
except Exception:
    def is_dataclass(obj: Any) -> bool:  # type: ignore
        return False
    def asdict(obj: Any) -> Dict[str, Any]:  # type: ignore
        return {}

# ----------------------------
# Helpers
# ----------------------------

def _is_mapping(x: Any) -> bool:
    try:
        return isinstance(x, Mapping)
    except Exception:
        return False

def _to_plain(obj: Any) -> Any:
    """Converte dataclasses/objetos simples em dict plano quando possível."""
    if _is_mapping(obj):
        return obj
    if is_dataclass(obj):
        try:
            return asdict(obj)
        except Exception:
            pass
    if hasattr(obj, "__dict__"):
        try:
            return {
                k: v
                for k, v in vars(obj).items()
                if not k.startswith("_") and not callable(v)
            }
        except Exception:
            pass
    return obj

def _dig(obj: Any, path: str) -> Any:
    """Acessa 'a.b.c' em dicts ou objetos via getattr/[] de forma tolerante."""
    cur = obj
    for part in path.split("."):
        if cur is None:
            return None
        if _is_mapping(cur):
            cur = cur.get(part)
        else:
            cur = getattr(cur, part, None)
    return cur

def _first_of(obj: Any, candidates: Sequence[str], default: Any = None) -> Any:
    """Retorna o primeiro campo existente entre candidatos (caminhos ponto)."""
    for c in candidates:
        v = _dig(obj, c)
        if v is not None:
            return v
    return default

def _split_rows_9(x: Any) -> List[str]:
    """
    Accepts either:
      - a flat 81-char string "012...9"
      - a list of 9 strings (already rows)
      - a list/iterable of 81 ints (0..9)
    Returns a list[str] with exactly 9 rows (len=9). Falls back to 9 empty rows.
    """
    if isinstance(x, str):
        s = "".join(ch for ch in x.strip() if ch.isdigit())
        if len(s) == 81:
            return [s[i:i+9] for i in range(0, 81, 9)]
        # list of 9 numeric strings?
        parts = x.strip().splitlines()
        if len(parts) == 9 and all(isinstance(p, str) and len(p.strip()) == 9 for p in parts):
            return [p.strip() for p in parts]
    if isinstance(x, (list, tuple)):
        if len(x) == 9 and all(isinstance(r, str) and len(r) == 9 for r in x):
            return list(x)  # already rows
        try:
            if len(x) >= 81:
                vals = list(x)[:81]
                s = "".join(str(int(max(0, min(9, v)))) for v in vals)  # type: ignore
                return [s[i:i+9] for i in range(0, 81, 9)]
        except Exception:
            pass
    return [""] * 9

def _coerce_int(x: Any, default: int = 0) -> int:
    try:
        return int(x)
    except Exception:
        return default

def _coerce_accept(x: Any) -> str:
    s = str(x).lower().strip()
    if s in ("ok", "accepted", "accept", "true", "1", "yes"):
        return "ok"
    if s in ("reject", "rejected", "false", "0", "no"):
        return "reject"
    return "reject"

def _coerce_log(raw: Any) -> List[Any]:
    """
    Accept solver logs in multiple shapes:
      - already a list of dicts
      - list of strings
      - list of tuples (tech, summary, elims, fills)
      - meta wrappers like {'log': [...]} or {'solver': {'log': [...]}} 
    Return a list.
    """
    if raw is None:
        return []
    if isinstance(raw, list):
        return raw
    if _is_mapping(raw):
        if isinstance(raw.get("log"), list):  # type: ignore
            return list(raw.get("log"))  # type: ignore
        if "solver" in raw and _is_mapping(raw["solver"]) and isinstance(raw["solver"].get("log"), list):  # type: ignore
            return list(raw["solver"]["log"])  # type: ignore
    return []

def _normalize_log(log: List[Any]) -> List[Dict[str, Any]]:
    norm: List[Dict[str, Any]] = []
    for i, raw in enumerate(log or []):
        tech = ""
        summary = ""
        elims: List[Any] = []
        fills: List[Any] = []
        if isinstance(raw, str):
            tech = "Note"
            summary = raw
        elif isinstance(raw, (list, tuple)):
            tech = str(raw[0]) if len(raw) > 0 else ""
            summary = str(raw[1]) if len(raw) > 1 else ""
            elims = list(raw[2]) if len(raw) > 2 and isinstance(raw[2], (list, tuple)) else []
            fills = list(raw[3]) if len(raw) > 3 and isinstance(raw[3], (list, tuple)) else []
        elif _is_mapping(raw):
            tech = (raw.get("tech") or raw.get("technique") or raw.get("name") or "")  # type: ignore
            summary = (raw.get("summary") or raw.get("desc") or raw.get("message") or str(raw))  # type: ignore
            elims = raw.get("elims") or raw.get("eliminations") or []  # type: ignore
            fills = raw.get("fills") or raw.get("placements") or []  # type: ignore
            if not isinstance(elims, list):
                elims = []
            if not isinstance(fills, list):
                fills = []
        else:
            tech = ""
            summary = str(raw)
        norm.append({"step": i, "tech": str(tech), "summary": str(summary), "elims": elims, "fills": fills})
    return norm

def _count_clues(grid: Any) -> int:
    # counts non-zero digits among first 81 positions
    if isinstance(grid, str):
        s = "".join(ch for ch in grid if ch.isdigit())
    else:
        if isinstance(grid, (list, tuple)) and len(grid) >= 81:
            try:
                s = "".join(str(int(max(0, min(9, v)))) for v in grid[:81])  # type: ignore
            except Exception:
                s = "".join(ch for ch in str(grid) if ch.isdigit())
        else:
            s = "".join(ch for ch in str(grid) if ch.isdigit())
    return sum(1 for ch in s[:81] if ch != "0")

def _band_for_score_v2(score: int) -> Dict[str, Any]:
    """
    Maps score_v2 to a difficulty band. Tuned to the user's rubric.
    """
    bands = [
        ("Easy", (10, 22)),
        ("Medium", (23, 50)),
        ("Hard", (51, 90)),
        ("Expert", (91, 180)),
    ]
    for level, (lo, hi) in bands:
        if lo <= score <= hi:
            return {"level": level, "range": [lo, hi], "ok": True}
    if score < 10:
        return {"level": "Easy", "range": [10, 22], "ok": False}
    return {"level": "Expert", "range": [91, 180], "ok": False}

def _reconstruct_log_from_solution(grid: str, solution: str) -> List[Dict[str, Any]]:
    """
    Build a simple, normalized log from the difference between puzzle `grid`
    and solved `solution`. One step per placement.
    """
    if not isinstance(grid, str) or not isinstance(solution, str):
        return []
    if len(grid) < 81 or len(solution) < 81:
        return []
    steps: List[Dict[str, Any]] = []
    for i, (gch, sch) in enumerate(zip(grid[:81], solution[:81])):
        gd = int(gch) if gch.isdigit() else 0
        sd = int(sch) if sch.isdigit() else 0
        if gd == 0 and sd != 0:
            r = i // 9
            c = i % 9
            steps.append({
                "step": len(steps),
                "tech": "DLX Exact Cover",
                "summary": f"Placed {sd} at r{r+1}c{c+1}",
                "elims": [],
                "fills": [{"cell": i, "r": r, "c": c, "digit": sd}],
            })
    return steps

# ----------------------------
# Public API
# ----------------------------

def outcome_to_jsonable(
    level: str,
    seed: int,
    symmetry: str,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Convert a generator/solver `result` into a flat jsonable dict with logs.
    Defensive to variations of internal shapes.
    """
    R = _to_plain(result)

    # Grid + solution (various possible locations)
    grid = _first_of(R, ("grid", "puzzle", "state.grid", "board", "solution_outcome.grid"), "")
    solution = _first_of(R, ("solution", "state.solution", "solution_outcome.solution"), "")

    # Stringify grids
    if isinstance(grid, list) and len(grid) >= 81 and all(isinstance(v, int) for v in grid[:81]):
        grid = "".join(str(max(0, min(9, int(v)))) for v in grid[:81])
    if isinstance(solution, list) and len(solution) >= 81 and all(isinstance(v, int) for v in solution[:81]):
        solution = "".join(str(max(0, min(9, int(v)))) for v in solution[:81])
    if not isinstance(grid, str):
        grid = "".join(str(x) for x in grid) if grid else ""
    if not isinstance(solution, str):
        solution = "".join(str(x) for x in solution) if solution else ""

    grid_rows = _split_rows_9(grid)
    solution_rows = _split_rows_9(solution) if len(solution) >= 81 else [""] * 9

    # Logs: tenta diversos pontos/caminhos comuns
    raw_log = None
    for cand in (
        "log",
        "solver_log",
        "steps",
        "meta.log",
        "solver.log",
        "solver.steps",
        "trace",
        "trace.steps",
        "solution_outcome.log",
    ):
        raw = _first_of(R, (cand,), None)
        raw_log = _coerce_log(raw)
        if raw_log:
            break
    if not raw_log and grid and solution and len(grid) >= 81 and len(solution) >= 81:
        # Síntese do log a partir da solução, sem tocar no pipeline/solver
        raw_log = _reconstruct_log_from_solution(grid, solution)

    log_norm = _normalize_log(raw_log or [])
    log_steps = len(log_norm)

    # Score v2
    score_v2 = _coerce_int(
        _first_of(R, ("score_v2", "score", "stats.score_v2", "stats.score", "solution_outcome.score"), None) or (log_steps * 2) or 10,
        10,
    )
    score_v2 = max(10, min(180, score_v2))
    score_band = _band_for_score_v2(score_v2)

    # Other metadata
    attempts = _coerce_int(_first_of(R, ("attempts", "stats.attempts"), 1), 1)
    elapsed_ms = _coerce_int(_first_of(R, ("elapsed_ms", "elapsed", "time_ms", "stats.elapsed_ms"), 0), 0)
    accept = _coerce_accept(_first_of(R, ("accept", "status", "accepted", "ok"), "reject"))
    clues = _count_clues(grid)

    # Legacy/compat fields
    score_legacy = _first_of(R, ("score", "stats.score"), None)
    if score_legacy is None:
        score_legacy = score_v2
    rank_max = _first_of(R, ("rank_max", "max_tech_rank", "stats.rank_max", "solver.rank_max", "solution_outcome.max_tech_rank"), None)
    xwing = _first_of(R, ("xwing", "xwing_count", "stats.xwing", "stats.xwing_count", "solution_outcome.xwing_count"), None)
    if xwing is None:
        xwing = 0
    steps_val = _first_of(R, ("steps", "stats.steps", "solver.steps_count"), None)
    if steps_val is None:
        steps_val = log_steps

    techniques_used = _first_of(R, ("techniques_used", "stats.techniques_used", "solution_outcome.techniques_used"), None)
    if techniques_used is None:
        # derive from normalized log
        seen = set()
        ordered = []
        for e in log_norm:
            t = (e.get("tech") or "").strip()
            if t and t not in seen:
                seen.add(t)
                ordered.append(t)
        techniques_used = ordered

    solved = _first_of(R, ("solved", "stats.solved"), None)
    if solved is None:
        solved = (accept == "ok" and isinstance(solution, str) and len(solution) >= 81)

    # ID
    rid = _first_of(R, ("id", "uid"), None)
    if not rid:
        rid = f"{seed}-{level}-{symmetry}"

    item: Dict[str, Any] = {
        "id": rid,
        "level": level,
        "seed": seed,
        "symmetry": symmetry,
        "accept": accept,
        "attempts": attempts,
        "elapsed_ms": elapsed_ms,
        "grid": grid,
        "grid_rows": grid_rows,
        "solution": solution,
        "solution_rows": solution_rows,
        "clues": clues,
        "log": log_norm,          # export always emits normalized log
        "log_norm": log_norm,
        "log_steps": log_steps,
        "score_v2": score_v2,
        "score_band": score_band,
        # legacy/compat mirrors
        "score": score_legacy,
        "steps": steps_val,
        "xwing": xwing,
        "techniques_used": techniques_used,
        "solved": solved,
    }
    if rank_max is not None:
        item["rank_max"] = rank_max
    return item
