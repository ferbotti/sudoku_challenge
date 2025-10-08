# Sudoku Challenge – Logical Sudoku Challenge Generator (v1.1)

## Overview
**Sudoku Challenge** generates Sudoku puzzles whose difficulty is driven by **human‑style logic** (not just clue count) and guarantees a **unique** solution. The pipeline now includes:
- **Uniqueness + solution via DLX** (exact cover), used for verification and as a fallback.
- **Human solver with normalized logging**; when a human solver does not emit steps, the **exporter synthesizes** a *placement‑only log* from `grid → solution` so replays are consistent.
- **Difficulty scoring v2 and level bands** (v1.1) aligned with the exporter:  
  - Easy: **10–22** | Medium: **23–50** | Hard: **51–90** | Expert: **91–180**.

Outputs:
- `sudoku_challenge.txt` (human‑readable with an embedded JSON for each puzzle)
- `SUDOKU_CHALLENGE_v1.jsonl` (one JSON per line, GUI‑ready)

---

## Project Structure

```
vibe_sudoku/
├── cli/
│   ├── main.py               # CLI (generate, accept, export)
│   └── export.py             # Normalization + log synthesis on export
├── core/                     # Bitmasks, helpers, types
├── generator/
│   ├── pipeline.py           # Orchestrates generation/acceptance (seed, symmetry, removals, previews)
│   ├── remover.py            # Clue‑removal strategies
│   └── prefilter.py          # Prefilters for invalid candidates
├── solver/
│   ├── solver.py             # Human solver + DLX fallback + score/verify
│   ├── search.py             # DLX exact cover (count/solve_single_solution)
│   ├── __init__.py           # Solver exports (verify, DLX, consts)
│   └── techniques/           # Strategies (singles, pairs, wings, fishes, etc.)
├── io/
│   └── writer.py             # TXT + JSONL writer
└── sudchallenge.py           # CLI wrapper (entrypoint)
```

---

## Generation Pipeline (summary)
1. **Seed & Symmetry** – fixed seed and symmetry pattern (`central|mirror|rot90|random`) guide removals.
2. **Controlled Clue Removal** – maintains uniqueness (checked with DLX) and monitors difficulty “previews.”
3. **Human Solver + Logs** – applies techniques in increasing complexity. When no human steps are emitted, the exporter **synthesizes** placement steps from the solution so `log_steps > 0` and replay works everywhere.
4. **Acceptance Criteria** – a puzzle is **accepted** when:
   - uniqueness is guaranteed;
   - `score_v2` falls within the target level band (**v1.1**: Easy 10–22, Medium 23–50, Hard 51–90, Expert 91–180);
   - (optional, via envs) key techniques are present for the level (e.g., Swordfish in Hard).
   - **strict** mode by score, or **hybrid** mode (clue‑band fallback).
5. **Export** – JSONL with puzzle, solution, logs, techniques, and metadata.

> Reproducibility note: seeds determine the puzzle family; time budgets (ms) can vary by machine — a `--deterministic` mode (fixed cycles instead of ms) is planned.

---

## Data Contract (v1.1) – key fields
- `id` (string) – e.g., `2024696-Hard-random`
- `level` (string) – `Easy|Medium|Hard|Expert`
- `seed` (int), `symmetry` (string)
- `accept` (string) – `ok|reject|ok_by_clueband`
- `attempts` (int), `elapsed_ms` (int)
- `grid`/`solution` (string, 81 chars) + `grid_rows`/`solution_rows` (9× strings)
- `clues` (int), `rank_max` (int|null), `solved` (bool)
- **Normalized log**: `log`, `log_norm`, `log_steps` (int), `steps` (fallback = `log_steps`)
- `techniques_used` (array<string>), `xwing` (int)
- **Scoring**: `score_v2` (10..180) + `score_band { level, range:[lo,hi], ok }` and `score` (legacy mirror)
- **Useful optionals**: `version`, `generated_at`, `given_positions`, `technique_counts`, `reject_stats`, `score_mode`, `unique`

> The exporter **synthesizes** a placement log when the human solver emits no events, ensuring `log_steps > 0`.

---

## Techniques (current state)
- **Core (enabled)**: Naked/Hidden Singles, Locked Candidates, Pairs/Triplets (when enabled in the registry), DLX fallback for solution/uniqueness check.
- **Wings & Fishes**: X‑Wing, Swordfish, Jellyfish — available and can be level‑gated via envs.
- **UR / BUG**: supported when registered/enabled in `techniques/registry.py` (acceptance may require them via envs).

### Environment flags (per‑level gates)
- `VIBE_REQUIRE_SWORDFISH_HARD=1` – require Swordfish in Hard  
- `VIBE_REQUIRE_JELLYFISH_EXPERT=1` – require Jellyfish in Expert  
- `VIBE_REQUIRE_UR_HARD=1` – require Unique Rectangle in Hard  
- `VIBE_REQUIRE_BUG_HARD=1` – require BUG in Hard  
- `VIBE_REQUIRE_BUGPLUSONE_EXPERT=1` – require BUG+1 in Expert

> Useful for “world‑class mode”: enforces that the human solver needed key techniques, not only DLX.

---

## Usage
Generate all 4 levels (with fallback when enabled):
```bash
python sudchallenge.py --seed 12345 --verbose --best-effort
```

Common params:
- `--seed N` – fix RNG
- `--symmetry central|mirror|rot90|random`
- `--best-effort` – allow hybrid mode (clue band)
- (planned) `--deterministic` – remove timing variance

Outputs:
- `sudoku_challenge.txt` – human‑readable + embedded JSON per puzzle
- `SUDOKU_CHALLENGE_v1.jsonl` – one JSON line per puzzle for the GUI

---

## GUI Integration (quick notes)
- Render from `grid_rows`/`solution_rows`; pin `given_positions` as fixed (derive if absent).
- Replay from the **normalized** `log` (if empty, the exporter synthesizes it).
- Difficulty badge: `score_v2` + `score_band.level`; sort by `{level, score_v2 desc, seed}`.
- Technique chips: `techniques_used` and/or `technique_counts` (derivable from `log`).

---

## Changelog (highlights since v1)
- **DLX** on by default to **guarantee uniqueness** and **always provide a solution**.
- **Exporter v1.1**: normalizes logs and **synthesizes** placement‑only logs when absent.
- **Score bands v1.1**: Easy 10–22 | Medium 23–50 | Hard 51–90 | Expert 91–180.
- **Per‑level env gates**: require key techniques (Swordfish/UR/BUG/BUG+1/Jellyfish).
- **Compatibility**: preserved `score` (legacy), `log_norm` = `log`, `steps` fallback, stable `id`.

---

## License
Experimental / academic use.  
Author: Fernando Botti (2025).
