# Building the Perfect NBA Team for the 2027 Basketball World Cup with Linear Programming

A 0-1 integer programming model that selects the optimal 12-player USA national squad for the 2027 FIBA Basketball World Cup in Qatar, built with Python, PuLP and the COIN-OR CBC solver.

From 369 eligible NBA players, the model maximizes total Box Plus/Minus (BPM) while respecting a $165M salary cap, a balanced spread over the five positions, and enough playing time to cover a full 40-minute game. The optimal squad scores **65.7 BPM** at a cost of **$161,437,631** and supplies **288.2 minutes per game**. All eleven benchmark instances solve in under 0.2 s.

## Problem definition

Each player is either selected or not selected. With binary decision variables `x_i` for the `n` eligible players:

```
maximize    sum(BPM_i * x_i)
subject to  sum(x_i) == 12                      # a World Cup roster has twelve names
            sum(SALARY_i * x_i) <= 165,000,000  # federation budget
            sum(MP_i * x_i) >= 200              # 5 players x 40 minutes
            1 <= sum(x_i for pos == p) <= 3     # for each of PG, SG, SF, PF, C
            x_i in {0, 1}
```

Why these rules:

| Real need | Rule in the model |
| --- | --- |
| A World Cup roster carries twelve names | Pick exactly 12 players |
| The USA federation has a fixed budget | Total 2027 salary <= 165,000,000 $ |
| The team must be balanced | At least one and at most three players at each of PG, SG, SF, PF, C |
| Five players must be on court for a whole game | Total minutes per game >= 200 |

BPM is used as the quality score because it measures a player's contribution per 100 possessions above league average on both ends of the court (`BPM = OBPM + DBPM`).

## Data

The input workbook `Input Datasets.xlsx` contains three sheets:

- `Salaries` — upcoming 2027 salaries
- `Per game performance` — position, games played, minutes per game
- `Advanced metrics` — BPM (plus OBPM and DBPM)

`project.py` joins the sheets by normalized player name, keeps players with at least 20 games and 4 minutes per game, and imputes a default $1M salary when none is found (flagged in the `imputed` column). The cleaned data is written as a plain-text, semicolon-separated table to `input/players.txt` with header:

```
id;player;pos;g;mp;salary;bpm;imputed
```

## Instances and pipeline

1. **Prepare** — build `input/players.txt` from the workbook.
2. **Filter** — keep non-dominated players (same position, cheaper and at least as good BPM), plus the top 10 BPM players per position. This reduces 369 players to 67 without losing the optimum (`base` and `raw` objectives both equal 65.7).
3. **Generate instances** — 11 variants in `output/instances/`: reference (`base`, `raw`), size (`size_15`, `size_30`, `size_60`), budget (`cap_100m`, `cap_300m`), minutes (`mp_0`), and special cases (`trivial`, `tiny`, `infeasible`).
4. **Solve** — each instance is solved exactly with `p.COIN_CMD` (gapRel = 0).
5. **Check & validate** — verify roster size, position limits, budget, minutes and objective consistency; write `output/validation.txt`.
6. **Report** — write `output/results.csv`, `output/roster_base.csv` and `output/charts.png`.

## Requirements

- Python 3
- `openpyxl`, `pulp` (4.2), `matplotlib`
- COIN-OR CBC solver (bundled with PuLP)

```
pip install openpyxl pulp matplotlib
```

## Run

```
python project.py
```

The script reads `Input Datasets.xlsx` from the repository root, regenerates all instance files and outputs, prints the results per instance and the selected twelve players.

## Results

| Instance | Players | Cap ($) | Status | Total BPM | Time (s) | Salary ($) | Minutes |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |
| base | 67 | 165,000,000 | Optimal | 65.7 | 0.094 | 161,437,631 | 288.2 |
| raw | 369 | 165,000,000 | Optimal | 65.7 | 0.154 | 161,437,631 | 288.2 |
| size_15 | 15 | 165,000,000 | Optimal | 32.8 | 0.380 | 158,040,309 | 255.0 |
| size_30 | 30 | 165,000,000 | Optimal | 43.6 | 0.121 | 164,701,419 | 286.6 |
| size_60 | 60 | 165,000,000 | Optimal | 56.2 | 0.097 | 164,013,235 | 282.6 |
| cap_100m | 67 | 100,000,000 | Optimal | 52.2 | 0.128 | 98,431,215 | 270.2 |
| cap_300m | 67 | 300,000,000 | Optimal | 83.7 | 0.131 | 299,962,992 | 316.8 |
| mp_0 | 67 | 165,000,000 | Optimal | 65.7 | 0.112 | 161,437,631 | 288.2 |
| trivial | 67 | 1,000,000,000,000 | Optimal | 94.5 | 0.130 | 489,284,839 | 357.4 |
| tiny | 15 | 165,000,000 | Optimal | 32.8 | 0.106 | 158,040,309 | 255.0 |
| infeasible | 67 | 17,755,014 | Infeasible | — | 0.129 | — | — |

Validation: all 11 instances behave as expected, the infeasible case is detected as `Infeasible`, and the dominance filter preserves the optimum.

Charts in `output/charts.png` show solve time vs pool size, objective vs salary cap, and objective vs minutes floor. The salary cap is the only binding constraint in the base instance.

## The optimal twelve

| Player | Pos | BPM | 2027 salary ($) | MPG |
| --- | --- | ---: | ---: | ---: |
| Matisse Thybulle | SG | 4.4 | 2,449,421 | 16.0 |
| Josh Minott | PF | 2.5 | 4,500,000 | 17.0 |
| LeBron James | SF | 3.5 | 3,876,529 | 33.2 |
| Craig Porter Jr. | PG | 2.0 | 2,406,205 | 17.9 |
| Victor Wembanyama | C | 10.7 | 16,868,246 | 29.2 |
| Jaylin Williams | PF | 2.7 | 7,774,648 | 19.6 |
| Paul Reed | C | 5.3 | 5,602,689 | 13.9 |
| Nikola Jokić | C | 14.2 | 59,033,114 | 34.8 |
| Deni Avdija | SF | 4.3 | 13,125,000 | 33.3 |
| Shai Gilgeous-Alexander | PG | 11.7 | 40,806,150 | 33.2 |
| Dru Smith | SG | 2.2 | 2,584,539 | 16.3 |
| Cam Spencer | SG | 2.2 | 2,411,090 | 23.8 |

## Repository structure

```
.
├── project.py             # full pipeline: preparation, model, instances, validation, charts
├── Input Datasets.xlsx    # source data
├── report.pdf             # full exam report (model, results, analysis)
├── input/
│   └── players.txt        # cleaned player table
└── output/
    ├── instances/         # 11 instance CSV files
    ├── results.csv        # solve results for all instances
    ├── roster_base.csv    # optimal twelve
    ├── validation.txt     # validation checks
    └── charts.png         # three benchmark plots
```

## Author

Firas Elloumi — exam project, *Optimization with Python and PuLP*.
