# Sudoku Challenge – Logical Sudoku Challenge Generator

## Overview

**Sudoku Challenge** is a generator of Sudoku puzzles with **difficulty controlled by human-style logical solving techniques**, not just by the number of clues.  

The goal is to create puzzles that are:

- **Uniquely solvable**, validated with an exact DFS/backtracking counter.  
- **Difficulty-graded** (Easy, Medium, Hard, Expert) based on the logical techniques required to solve them.  
- **Solver-logged**, producing a step-by-step record of how a human could solve the puzzle.  
- **Exported in dual formats**:  
  - `sudoku_challenge.txt` – human-readable.  
  - `sudoku_challenge.jsonl` – structured for direct GUI integration.  

---

## Project Structure

```

vibe_sudoku/
├── cli/
│   └── main.py           # Command line entrypoint
├── core/                 # Grid utilities, bitmasks, shared dataclasses
├── generator/
│   ├── pipeline.py       # Orchestrates puzzle generation
│   ├── remover.py        # Clue removal strategies
│   └── prefilter.py      # Filters invalid candidates early
├── solver/
│   ├── solver.py         # Human-style solver + exact fallback
│   ├── **init**.py       # Exports solver constants
│   └── techniques/       # Logical strategies (singles, pairs, x-wings…)
├── io/
│   └── writer.py         # Writes puzzles to TXT + JSONL
└── sudchallenge.py       # Root script (CLI entrypoint)

```

---

## Generation Pipeline

The generator enforces a strict acceptance pipeline:

1. **Seed & Symmetry**  
   - A full valid Sudoku grid is seeded from RNG.  
   - A symmetry pattern (e.g., central, mirror, rot90, random) controls clue removals.

2. **Controlled Clue Removal**  
   - `remover.py` progressively deletes numbers while keeping the puzzle uniquely solvable.  
   - Preview heuristics with step/time budgets detect whether the puzzle is on track toward the target difficulty.

3. **Human Solver with Logging**  
   - The human solver applies logical techniques in ascending difficulty:  
     - Naked Singles, Hidden Singles  
     - Locked Candidates, Pairs, Triplets  
     - X-Wings, Swordfish, etc.  
   - Each step logs:
     - Technique used  
     - Placements (new digits)  
     - Eliminations (removed candidates)  

4. **Acceptance Criteria**  
   A puzzle is accepted if:  
   - It has a **unique solution**.  
   - Its **score falls within the target band**:  
     - Easy: 20–120  
     - Medium: 121–300  
     - Hard: 301–800  
     - Expert: 801+  
   - Required techniques for that level appear in the solving log.  

   If strict criteria fail, a **hybrid fallback** may accept puzzles if they meet **clue band + minimum steps thresholds**.

5. **Export**  
   - Accepted puzzles are written in `.txt` and `.jsonl`.  
   - JSONL contains all metadata needed for GUI playback: puzzle, solution, techniques, logs, and stats.

---

## Outputs

### Human-Readable TXT
Example:
```

=== PUZZLE START ===
ID: 12345-Easy-random
LEVEL: Easy
SEED: 12345
SYMMETRY: random
ACCEPT: ok
ATTEMPTS: 1
TIME_MS: 37
CLUES: 45
STEPS: 36
SCORE: 36
GRID:
...
SOLUTION:
...
JSON_START
{ ...full JSON payload... }
JSON_END
=== PUZZLE END ===

````

### JSONL
One JSON object per line, easy for GUI streaming.  
Includes:
- `grid`, `solution`  
- `techniques_used`, `technique_counts`, `log`  
- `score`, `clues`, `given_positions`  
- Metadata: `seed`, `symmetry`, `accept`, `score_mode`

---

## Key Challenges

1. **Real difficulty control**  
   - Clue count alone does not define difficulty.  
   - Ensuring that required techniques (e.g., Hidden Singles for Medium) actually appear is non-trivial.

2. **Maintaining uniqueness**  
   - Every clue removal must be checked for uniqueness.  
   - This is computationally expensive; solved with pruning, previews, and early-stop counters.

3. **Determinism vs. randomness**  
   - Seeds ensure reproducibility.  
   - But heuristics with **time budgets** can vary across machines.  
   - Planned: `--deterministic` mode (fixed iterations, no ms-based budgets).

4. **Fallback acceptance**  
   - Without fallback, some levels may never generate within attempt budgets.  
   - With fallback, puzzles remain playable while ensuring GUI always has data.

5. **Rich export for GUI**  
   - Besides puzzles, full solver logs are embedded.  
   - JSONL format supports timeline replay, candidate eliminations, and difficulty analytics.

---

## Technical Difficulties

- **Incomplete human solver**  
  - Current version implements mainly Singles.  
  - Medium/Hard/Expert levels are underestimated until advanced techniques (Pairs, Triplets, X-Wings) are added.

- **Performance balancing**  
  - Medium generation is the hardest to stabilize: too many singles → Easy; too few → Expert.  
  - Solution: adaptive removal windows, solver budgets, and “mender” strategies.

- **Detailed logs**  
  - Each solver step logs placements and eliminations.  
  - Essential for a GUI replay feature.

---

## Usage

### Generate puzzles
```bash
python sudchallenge.py --verbose --seed 12345 --best-effort
````

### CLI Options

* `--seed N` → fix RNG seed.
* `--symmetry central|mirror|rot90|random` → enforce symmetry.
* `--best-effort` → allow hybrid fallback acceptance.
* `--deterministic` (planned) → fully reproducible runs.

### Outputs

* `sudoku_challenge.txt` – human-readable, with embedded JSON.
* `sudoku_challenge.jsonl` – machine-readable, one JSON per puzzle.

---

## Next Steps

* Implement more advanced logical techniques (Pairs, Triplets, X-Wings, Swordfish).
* Add full `--deterministic` mode.
* Develop GUI integration:

  * Highlight given clues.
  * Replay solver steps with animations.
  * Show stats and difficulty badges.

---

## License

Experimental / academic use.
Author: Fernando Botti (2025).