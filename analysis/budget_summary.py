"""Summarize seven-day upstream coverage from event_scores.py.

Each configuration contributes one rank. Each run uses its own budget trigger.
Covered episode counts use integers to preserve ties before ranking.
"""
import csv
from collections import defaultdict
from fractions import Fraction
from math import sqrt
from pathlib import Path
from statistics import mean

ANALYSIS = Path(__file__).resolve().parent
BUDGETS = (39, 45)


def read_rows(name):
    with (ANALYSIS / (name + ".csv")).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def write_rows(name, rows):
    with (ANALYSIS / (name + ".csv")).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def average_ranks(values):
    return [
        (1 + sum(v < x for v in values) + sum(v <= x for v in values)) / 2
        for x in values
    ]


def spearman(x, y):
    a, b = average_ranks(x), average_ranks(y)
    ca = [v - mean(a) for v in a]
    cb = [v - mean(b) for v in b]
    return sum(i * j for i, j in zip(ca, cb)) / sqrt(sum(i * i for i in ca) * sum(j * j for j in cb))


def main():
    runs = {}
    onset_counts = []
    margins = defaultdict(list)
    daily_check = {(r["model"], r["seed"], int(r["limit"])): int(r["covered"])
                   for r in read_rows("false_budget_check")}
    for r in read_rows("episode_margins"):
        margins[r["mode"], r["model"], r["seed"]].append(r)
    for row in read_rows("run_summary"):
        mode, model, seed = key = row["mode"], row["model"], row["seed"]
        cases = margins[key]
        total = len(cases)
        assert len({c["episode"] for c in cases}) == total == 10
        fixed = sum(float(c["margin_m"]) > 0 for c in cases)
        assert fixed / total == float(row["C7"])
        counts = {m: sum(int(c["min_false"]) <= m for c in cases) for m in BUDGETS}
        runs[key] = {"rmse15": float(row["rmse15"]), "fixed": Fraction(fixed, total),
                     **{m: Fraction(n, total) for m, n in counts.items()}}
        for m, n in counts.items():
            if mode == "P1":
                assert n == daily_check[model, seed, m]
            onset_counts.append(dict(mode=mode, model=model, seed=seed, budget=m,
                                     eligible=total, covered=n, coverage=n / total))
    write_rows("budget_by_run", onset_counts)

    p1 = defaultdict(list)
    for (mode, model, seed), row in runs.items():
        if mode == "P1":
            p1[model].append(row)
    correlations = []
    for include_climatology in (True, False):
        names = [name for name in p1 if include_climatology or name != "Climatology"]
        rmse = [mean(run["rmse15"] for run in p1[name]) for name in names]
        for rule in ("fixed", *BUDGETS):
            coverage = [mean(run[rule] for run in p1[name]) for name in names]
            correlations.append(dict(mode="P1", configurations=len(names),
                                     climatology=int(include_climatology),
                                     trigger="fixed" if rule == "fixed" else "budget",
                                     budget="" if rule == "fixed" else rule,
                                     rho_rmse15_coverage=spearman(rmse, coverage)))
    write_rows("budget_rank_correlations", correlations)

    steps = read_rows("false_budget_steps")
    reach = []
    for model in p1:
        point = min((r for r in steps if r["model"] == model and float(r["C7"]) >= 0.7),
                    key=lambda r: int(r["max_false"]))
        reach.append(dict(model=model, budget=int(point["max_false"]),
                          per_100=float(point["F_limit"]), attained=float(point["C7"])))
    write_rows("budget_to_seventy", sorted(reach, key=lambda r: r["budget"]))

    table = []
    for seed in sorted({seed for mode, model, seed in runs if model == "LSTM C"}, key=int):
        row = [seed]
        for mode in ("P0", "P1"):
            row.extend(str(round(10 * runs[mode, "LSTM C", seed][budget])) for budget in BUDGETS)
        table.append(" & ".join(row) + r" \\")
    (ANALYSIS.parent / "tables" / "seed_budgets.tex").write_text("\n".join(table) + "\n", encoding="utf-8")

    for row in correlations:
        print(row["configurations"], row["trigger"], row["budget"], f'{row["rho_rmse15_coverage"]:+.4f}')
    print("First budget for seven of ten episodes:", sorted(reach, key=lambda r: r["budget"])[0])


if __name__ == "__main__":
    main()
