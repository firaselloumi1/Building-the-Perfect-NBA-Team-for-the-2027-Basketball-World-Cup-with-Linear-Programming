import os
import sys
import time
import random
import openpyxl
import pulp as p
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


IN = "input/players.txt"
OUT = "output"
POSITIONS = ["PG", "SG", "SF", "PF", "C"]
ROSTER, CAP, MIN_MP = 12, 165_000_000, 200
ID, NAME, POS, G, MP, SALARY, BPM, IMPUTED = range(8)
HEADER = "id;player;pos;g;mp;salary;bpm;imputed"


def key(name):
    return "".join(c for c in str(name).lower() if c.isascii() and c.isalpha())


def advanced(book):
    return {key(r[1]): float(r[26])
            for r in book["Advanced metrics"].iter_rows(min_row=2, values_only=True) if r[1]}


def salaries(book):
    sal = {}
    for r in book["Salaries"].iter_rows(min_row=3, values_only=True):
        sal.setdefault(key(r[1]), next((float(c) for c in r[3:10] if c is not None), None))
    return sal


def player_rows(book, adv, sal):
    rows = []
    for r in book["Per game performance"].iter_rows(min_row=2, values_only=True):
        if not r[1]:
            continue
        g, k = int(r[5]), key(r[1])
        mp, bpm = float(r[7]), adv[k]
        if g < 20 or mp < 4:
            continue
        s = sal.get(k)
        rows.append([r[1], r[4], g, mp,
                     1_000_000.0 if s is None else s, bpm, int(s is None)])
    return rows


def prepare():
    os.makedirs(os.path.dirname(IN), exist_ok=True)
    book = openpyxl.load_workbook("Input Datasets.xlsx", read_only=True, data_only=True)
    rows = player_rows(book, advanced(book), salaries(book))
    write_table(IN, HEADER, [[i] + row for i, row in enumerate(rows)])


def read_players(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()[1:]
    return [[int(c[ID]), c[NAME], c[POS], int(float(c[G])), float(c[MP]),
             float(c[SALARY]), float(c[BPM]), int(c[IMPUTED])]
            for c in (line.split(";") for line in lines)]


def write_table(path, header, rows):
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n")
        for row in rows:
            f.write(";".join(map(str, row)) + "\n")


def dominate(players):
    def worse(i, j):
        a, b = players[i], players[j]
        return (a[POS] == b[POS] and b[SALARY] <= a[SALARY] and b[BPM] >= a[BPM]
                and (b[SALARY] < a[SALARY] or b[BPM] > a[BPM]))
    n = len(players)
    keep = {i for i in range(n) if not any(worse(i, j) for j in range(n) if i != j)}
    count = {}
    for i in sorted(range(n), key=lambda i: -players[i][BPM]):
        pos = players[i][POS]
        count[pos] = count.get(pos, 0) + 1
        if count[pos] <= 10:
            keep.add(i)
    return [players[i] for i in range(n) if i in keep]


def stratified(players, k, seed=8):
    random.seed(seed)
    chosen = []
    for pos in POSITIONS:
        pool = [i for i, q in enumerate(players) if q[POS] == pos]
        chosen += random.sample(pool, min(k, len(pool)))
    return [players[i] for i in sorted(chosen)]


def solve(players, cap, min_mp):
    start = time.perf_counter()                   # EXAM STEP 5: time this solve
    model = p.LpProblem("Team", p.LpMaximize)
    n = len(players)
    x = [model.add_variable("x_" + str(i), cat="Binary") for i in range(n)]
    model += p.lpSum(players[i][BPM] * x[i] for i in range(n))
    model += p.lpSum(x) == ROSTER
    model += p.lpSum(players[i][SALARY] * x[i] for i in range(n)) <= cap
    model += p.lpSum(players[i][MP] * x[i] for i in range(n)) >= min_mp
    for pos in POSITIONS:
        group = [x[i] for i, q in enumerate(players) if q[POS] == pos]
        model += p.lpSum(group) >= 1
        model += p.lpSum(group) <= 3
    stats = model.solve(p.COIN_CMD(msg=False, gapRel=0))
    if stats.status_str != "Optimal":
        return {"status": stats.status_str, "objective": None,
                "time": time.perf_counter() - start, "picked": []}
    picked = [i for i in range(n) if p.value(x[i]) is not None and p.value(x[i]) > 0.5]
    return {"status": "Optimal", "objective": p.value(model.objective),
            "time": time.perf_counter() - start, "picked": picked}


def check(res, players, cap, min_mp):
    if res["status"] != "Optimal":
        return True
    picked = [players[i] for i in res["picked"]]
    if len(picked) != ROSTER or any(not 1 <= sum(q[POS] == pos for q in picked) <= 3
                                    for pos in POSITIONS):
        return False
    cost = sum(q[SALARY] for q in picked)
    minutes = sum(q[MP] for q in picked)
    quality = sum(q[BPM] for q in picked)
    return (cost <= cap + 1e-6 and minutes >= min_mp - 1e-6
            and abs(res["objective"] - quality) < 1e-6)


def reference_instances(players, dom):
    return [("base", dom, CAP, MIN_MP, "Optimal"),
            ("raw", players, CAP, MIN_MP, "Optimal")]


def size_instances(dom):
    definitions = []
    for k in (3, 6, 12):
        name = f"size_{5 * k}"
        definitions.append((name, stratified(dom, k), CAP, MIN_MP, "Optimal"))
    return definitions


def budget_instances(dom):
    definitions = []
    for millions in (100, 300):
        name = f"cap_{millions}m"
        definitions.append((name, dom, millions * 1_000_000, MIN_MP, "Optimal"))
    return definitions


def minutes_instances(dom):
    return [("mp_0", dom, CAP, 0, "Optimal")]


def special_instances(dom):
    cheapest_twelve = sum(sorted(q[SALARY] for q in dom)[:ROSTER]) - 1
    return [("trivial", dom, 10 ** 12, 0, "Optimal"),
            ("tiny", stratified(dom, 3), CAP, MIN_MP, "Optimal"),
            ("infeasible", dom, cheapest_twelve, MIN_MP, "Infeasible")]


def instance_definitions(players, dom):
    return (reference_instances(players, dom)
            + size_instances(dom)
            + budget_instances(dom)
            + minutes_instances(dom)
            + special_instances(dom))


def write_instance_files(folder, definitions):
    specs = []
    for name, pool, cap, min_mp, expected in definitions:
        path = os.path.join(folder, name + ".csv")
        write_table(path, HEADER, pool)
        specs.append([name, path, cap, min_mp, expected])
    return specs


def make_instances(players, dom):
    folder = os.path.join(OUT, "instances")
    os.makedirs(folder, exist_ok=True)
    for old in os.listdir(folder):
        os.remove(os.path.join(folder, old))
    return write_instance_files(folder, instance_definitions(players, dom))


def run(specs):
    rows = []
    for name, path, cap, min_mp, expected in specs:
        pool = read_players(path)
        res = solve(pool, cap, min_mp)
        picked = [pool[i] for i in res["picked"]]
        rows.append([name, len(pool), cap, min_mp, res["status"],
                     "" if res["objective"] is None else res["objective"],
                     round(res["time"], 4), int(sum(q[SALARY] for q in picked)),
                     round(sum((q[MP] for q in picked), 0.0), 1),
                     check(res, pool, cap, min_mp) and res["status"] == expected,
                     ", ".join(q[NAME] for q in picked)])
        if name == "base":
            write_table(os.path.join(OUT, "roster_base.csv"), HEADER, picked)
    header = "instance;n;cap;min_mp;status;objective;time_s;salary;minutes;valid;decisions"
    write_table(os.path.join(OUT, "results.csv"), header, rows)
    return rows


def validate(rows):
    by = {row[0]: row for row in rows}
    lines = ["all_instances_valid=" + str(all(row[9] for row in rows)),
             "infeasible_status=" + by["infeasible"][4],
             "base_objective=" + str(by["base"][5]),
             "raw_objective=" + str(by["raw"][5]),
             "filter_keeps_optimum=" + str(by["base"][5] == by["raw"][5])]
    with open(os.path.join(OUT, "validation.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))


def charts(rows):
    by = {row[0]: row for row in rows}
    plots = [("Time vs pool size", "players", "seconds",
              ("size_15", "size_30", "size_60", "base", "raw"), 1, 6, 1),
             ("Objective vs cap", "cap (M$)", "total BPM",
              ("cap_100m", "base", "cap_300m"), 2, 5, 1_000_000),
             ("Objective vs minutes", "minutes", "total BPM",
              ("mp_0", "base"), 3, 5, 1)]
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
    for a, (title, xl, yl, names, xi, yi, div) in zip(ax, plots):
        a.plot([by[n][xi] / div for n in names], [by[n][yi] for n in names], "o-")
        a.set(xlabel=xl, ylabel=yl, title=title)
        a.grid(True)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "charts.png"), dpi=130)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    prepare()
    os.makedirs(OUT, exist_ok=True)
    players = read_players(IN)                    # EXAM STEP 1: read input file
    dom = dominate(players)
    specs = make_instances(players, dom)          # EXAM STEP 3: instance files
    solve(stratified(players, 1), CAP, MIN_MP)
    rows = run(specs)                            # STEPS 2, 4, 5: solve/check/output
    validate(rows)                               # EXAM STEP 4: validation.txt
    charts(rows)                                 # EXAM STEP 6: charts.png
    for row in rows:
        print(row[0], row[4], row[5], row[6])
    print("\nSelected 12 players:")
    for i, q in enumerate(read_players(os.path.join(OUT, "roster_base.csv")), 1):
        print(" ", i, q[NAME], "(" + q[POS] + ")")


if __name__ == "__main__":
    main()
