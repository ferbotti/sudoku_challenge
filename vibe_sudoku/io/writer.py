from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_text(items: Iterable[Dict[str, Any]], out_path: Path) -> None:
    """
    Writes a human-readable .txt summary (legacy format kept for compatibility).
    De-duplicated: all scoring and logging content comes precomputed from export.outcome_to_jsonable.
    """
    items_list = list(items)
    _ensure_parent(out_path)
    with out_path.open("w", encoding="utf-8") as f:
        f.write("# SUDOKU_CHALLENGE_v1\n")
        f.write(f"# items: {len(items_list)}\n\n")
        for obj in items_list:
            f.write("=== PUZZLE START ===\n")
            f.write(f"ID: {obj.get('id')}\n")
            f.write(f"LEVEL: {obj.get('level')}\n")
            f.write(f"SEED: {obj.get('seed')}\n")
            f.write(f"SYMMETRY: {obj.get('symmetry')}\n")
            f.write(f"ACCEPT: {obj.get('accept')}\n")
            f.write(f"ATTEMPTS: {obj.get('attempts')}\n")
            f.write(f"TIME_MS: {obj.get('elapsed_ms')}\n")
            f.write(f"CLUES: {obj.get('clues')}\n")
            f.write("GRID:\n")
            for row in obj.get("grid_rows", []):
                f.write((row or "") + "\n")
            f.write("SOLUTION:\n")
            for row in obj.get("solution_rows", []):
                f.write((row or "") + "\n")
            f.write("=== PUZZLE END ===\n\n")


def write_jsonl(items: Iterable[Dict[str, Any]], out_path: Path) -> None:
    """
    Writes JSONL with all metadata needed by the frontend, including logs.
    Strictly no recomputation here: items must already contain 'log', 'log_norm',
    'log_steps', 'score_v2', 'score_band'.
    """
    _ensure_parent(out_path)
    with out_path.open("w", encoding="utf-8") as f:
        for obj in items:
            # Ensure minimal presence for FE
            obj.setdefault("log", [])
            obj.setdefault("log_norm", [])
            obj.setdefault("log_steps", len(obj["log"]))
            obj.setdefault("score_v2", 10)
            obj.setdefault("score_band", {"level": "Easy", "range": [10, 22], "ok": True})
            json.dump(obj, f, ensure_ascii=False)
            f.write("\n")
