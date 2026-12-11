"""Change the number of consecutive low-water days that separate upstream episodes."""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from fractions import Fraction
from math import sqrt
from pathlib import Path
from statistics import mean

PROJECT = Path(__file__).resolve().parents[1]
STAGE = 4.0
HORIZON = 15
LEAD = 7
BASE_COUNT = 1280
BUDGETS = (39, 45)


def ordinal(text):
    return date.fromisoformat(text).toordinal()


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_inputs(repository):
    directory = repository / "source_experiment" / "dados_individuais"
    metadata = repository / "data" / "derived" / "analysis_metadata.json"
    names = json.loads(metadata.read_text(encoding="utf-8"))["model_labels"]
    observed = {}
    observed_max = {}
    forecasts = defaultdict(dict)
    with (directory / "F7_PREVISOES_PAREADAS_MAX_P1.csv").open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            t = ordinal(row["origem"])
            horizon = int(row["h"])
            model = names[row["modelo"]]
            if horizon == 1 and model == "Persistence":
                for day, level in ((t + 1, row["obs_m"]), (t - 1, row["pred_m"])):
                    assert observed.setdefault(day, float(level)) == float(level)
            if horizon == HORIZON:
                forecasts[model, row["semente"]][t] = float(row["pred_m"])
                assert observed_max.setdefault(t, float(row["obs_m"])) == float(row["obs_m"])
    catalogue = []
    with (directory / "F8_G2_EPISODIOS_CATALOGO.csv").open(encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            if float(row["limiar_m"]) == STAGE:
                catalogue.append((ordinal(row["inicio"]), ordinal(row["fim"])))
    return observed, observed_max, forecasts, catalogue


def cluster(observed, catalogue, separation):
    first, last = min(observed), max(observed)
    assert len(observed) == last - first + 1
    high = sorted(t for t, y in observed.items() if y > STAGE)
    episodes = []
    for day in high:
        if episodes and day - episodes[-1][1] <= separation:
            episodes[-1] = (episodes[-1][0], day)
        else:
            episodes.append((day, day))
    # The seven-day catalogue identifies the episode already in progress at the left edge.
    boundary = next((a, b) for a, b in catalogue if a < first <= b)
    if separation >= 7:
        assert boundary[0] < high[0] <= boundary[1] <= episodes[0][1]
        episodes[0] = (boundary[0], episodes[0][1])
    else:
        # The observed low stretch begins on 31 December, before the first issue.
        # It separates the first January rise even without the earlier daily levels.
        assert high[0] - first >= separation and observed[first] <= STAGE
    if separation == 7:
        assert episodes == [(a, b) for a, b in catalogue if first <= b and a <= last]
    return episodes


def ranks(values):
    return [(1 + sum(x < v for x in values) + sum(x <= v for x in values)) / 2 for v in values]


def spearman(x, y):
    a, b = ranks(x), ranks(y)
    center = (len(a) + 1) / 2
    covariance = sum((i - center) * (j - center) for i, j in zip(a, b))
    norm = sqrt(sum((i - center)**2 for i in a) * sum((j - center)**2 for j in b))
    return covariance / norm


def summarize(separation, observed, target, forecasts, catalogue):
    episodes = cluster(observed, catalogue, separation)
    last = forecasts["Persistence", "-1"]
    dates = set(target)
    assert all(set(series) == dates for series in forecasts.values())
    assert len(dates) == max(dates) - min(dates) + 1
    # All fifteen-day targets extending beyond the daily record stay below the threshold.
    assert all(target[t] <= STAGE for t in dates if t + HORIZON > max(observed))
    excluded = {day for a, b in episodes for day in range(a, b + 2)}
    preventive = dates - excluded
    positive = {t for t in preventive if any(t < s <= t + HORIZON for s, _ in episodes)}
    assert positive == {t for t in preventive if target[t] > STAGE}
    negative = {t for t in preventive - positive if last[t] <= STAGE}
    onsets = [s for s, _ in episodes if min(dates) + HORIZON <= s <= max(dates)
              and preventive.intersection(range(s - HORIZON, s))]
    useful = [[t for t in range(s - HORIZON, s - LEAD + 1) if t in preventive and last[t] <= STAGE]
              for s in onsets]
    scale = len(preventive)
    budgets = [(kind, nominal, nominal if kind == "count" else nominal * scale // BASE_COUNT)
               for kind in ("count", "rate") for nominal in BUDGETS]
    records = {key: defaultdict(list) for key in budgets}
    errors = defaultdict(list)
    actual = defaultdict(list)
    for (model, seed), series in sorted(forecasts.items()):
        best = [max((series[t] for t in days), default=float("-inf")) for days in useful]
        costs = [sum(series[t] >= score for t in negative) if days else None
                 for score, days in zip(best, useful)]
        errors[model].append(sqrt(mean((series[t] - target[t])**2 for t in dates)))
        actual[model].append(Fraction(sum(v > STAGE for v in best), len(best)))
        negative_scores = sorted((series[t] for t in negative), reverse=True)
        for key in budgets:
            amount = key[2]
            gate = negative_scores[amount]
            kept = sum(v > gate for v in negative_scores)
            covered = sum(c is not None and c <= amount for c in costs)
            assert covered == sum(v > gate for v in best) and kept <= amount
            records[key][model].append(Fraction(covered, len(best)))
    groups = sorted(errors)
    correlation = []
    values = []
    for (kind, nominal, limit), models in records.items():
        row = dict(separation_days=separation, eligible_dates=scale, eligible_onsets=len(onsets),
                   budget_type=kind, nominal_count=nominal, allowed_false=limit)
        for model in groups:
            values.append(dict(**row, model=model, fixed_coverage=float(mean(actual[model])),
                               maximum_coverage=float(mean(models[model]))))
        for names in [groups, [m for m in groups if m != "Climatology"]]:
            rmse = [mean(errors[m]) for m in names]
            correlation.append(dict(**row, configurations=len(names),
                                    rho_fixed=spearman(rmse, [mean(actual[m]) for m in names]),
                                    rho_budget=spearman(rmse, [mean(models[m]) for m in names])))
    return values, correlation


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", nargs="?", type=Path, default=PROJECT)
    args = parser.parse_args()
    inputs = read_inputs(args.repository)
    values, correlations = [], []
    for separation in (3, 7, 14):
        scores, coefficients = summarize(separation, *inputs)
        values.extend(scores)
        correlations.extend(coefficients)
    central = [r for r in values if r["separation_days"] == 7 and r["budget_type"] == "count"]
    assert all(r["eligible_dates"] == BASE_COUNT and r["eligible_onsets"] == 10 for r in central)
    checks = defaultdict(list)
    with (PROJECT / "analysis" / "false_budget_check.csv").open() as source:
        for r in csv.DictReader(source):
            checks[r["model"], int(r["limit"])].append(Fraction(int(r["covered"]), 10))
    assert len(central) == len(checks)
    assert all(r["maximum_coverage"] == float(mean(checks[r["model"], r["allowed_false"]])) for r in central)
    fixed = defaultdict(list)
    with (PROJECT / "analysis" / "run_summary.csv").open() as source:
        for row in csv.DictReader(source):
            if row["mode"] == "P1":
                fixed[row["model"]].append(Fraction(row["C7"]))
    assert all(r["fixed_coverage"] == float(mean(fixed[r["model"]])) for r in central)
    write_csv(PROJECT / "analysis" / "merge_coverage.csv", values)
    write_csv(PROJECT / "analysis" / "merge_sensitivity.csv", correlations)


if __name__ == "__main__":
    main()
