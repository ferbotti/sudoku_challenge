# SUDOKU_CHALLENGE — Data Contract (v1.1)

## Visão geral
Contrato alinhado ao JSONL atual. v1.1 é *backward-compatible* com v1, mas:
- adota `grid`/`solution` como **string(81)** (além de `grid_rows`/`solution_rows`);
- fixa o formato de log **normalizado**: `tech`, `summary`, `fills`, `elims`;
- acrescenta metadados opcionais úteis ao FE.

## Campos (v1.1)
- `id`: **string** — `{seed}-{level}-{symmetry}` (fallbacks permitidos).
- `version`: **string** — ex.: `SUDOKU_CHALLENGE_v1`. *(opcional, recomendado)*
- `generated_at`: **string (YYYY-MM-DD HH:MM:SS)** — timestamp do lote. *(opcional, recomendado)*
- `level`: **"Easy"|"Medium"|"Hard"|"Expert"**
- `seed`: **integer**
- `symmetry`: **string** — ex.: `random|central|mirror|rot90`
- `accept`: **"ok"|"reject"|"ok_by_clueband"**
- `attempts`: **integer**
- `elapsed_ms`: **integer**
- `grid`: **string(81)** — dígitos `0..9` (`0`=vazio)
- `grid_rows`: **array[9] string(9)**
- `solution`: **string(81)**
- `solution_rows`: **array[9] string(9)**
- `clues`: **integer 0..81**
- `given_positions`: **array<int 0..80>** — onde `grid[i] != 0`. *(opcional; derivável)*
- `log`: **array<object>** — **normalizado** (ou sintetizado).
- `log_norm`: **array<object>** — alias do `log` (normalizado).
- `log_steps`: **integer**
- `steps`: **integer** — default = `log_steps`
- `techniques_used`: **array<string>** — únicas em ordem de aparição no log
- `xwing`: **integer** — se rastreado
- `score_v2`: **integer 10..180**
- `score_band`: **object** — `{ level: string, range: [lo, hi], ok: boolean }`
- `score`: **integer** — *legacy*, espelha `score_v2`
- `rank_max`: **integer|null**
- `solved`: **boolean**
- `score_mode`: **"strict"|"hybrid"** — *(opcional; derivável por `accept`)*
- `reject_stats`: **object<string,int>|null** — *(opcional)*
- `technique_counts`: **object<string,int>|null** — *(opcional)*
- `unique`: **boolean** — unicidade garantida *(opcional; true)*

### Formato do passo de log (normalizado)
```json
{
  "step": 0,
  "tech": "DLX Exact Cover",
  "summary": "Placed 7 at r5c3",
  "elims": [],
  "fills": [{"cell": 42, "r": 4, "c": 6, "digit": 7}]
}
