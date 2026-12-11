"""Fit upstream daily triggers on development folds and score the fixed triggers.

The development CSV uses the same columns as the paired MAX evaluation CSV.
Its rows must be held-out forecasts from the six hydrological years ending in
2017 through 2022. Supply the persistence forecasts with every model export.
The episode catalogue covers both periods. Output is one row per run and budget.
"""
import argparse
import csv
import math
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

HORIZON = 15
LEAD = 7
EVENT_LEVEL = 4.0
REFERENCE_DATES = 1280
BUDGETS = (39, 45)
PERSISTENCE = ("B_MAX_PERS", "-1")
DEVELOPMENT_START = date(2016, 10, 1)
DEVELOPMENT_END = date(2022, 9, 30)
TEST_START = date(2023, 1, 1)
TEST_END = date(2026, 9, 30)
DAY = timedelta(days=1)


def csv_rows(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        yield from csv.DictReader(handle)


def load_predictions(path, start, end):
    series = defaultdict(dict)
    targets = {}
    for row in csv_rows(path):
        issue = date.fromisoformat(row["origem"])
        if not start <= issue <= end or int(row["h"]) != HORIZON:
            continue
        key = (row["modelo"], row["semente"])
        score, target = float(row["pred_m"]), float(row["obs_m"])
        if not (math.isfinite(score) and math.isfinite(target)):
            raise ValueError(f"Nonfinite forecast or outcome for {key} on {issue}")
        if issue in series[key] or targets.setdefault(issue, target) != target:
            raise ValueError(f"Duplicate or inconsistent record for {key} on {issue}")
        series[key][issue] = score
    if PERSISTENCE not in series:
        raise ValueError(f"Missing persistence forecasts from {start} to {end}")
    dates = set(targets)
    if any(set(run) != dates for run in series.values()):
        raise ValueError("Use forecast runs with common eligible issue dates")
    return series


def load_events(path):
    return [(date.fromisoformat(row["inicio"]), date.fromisoformat(row["fim"]))
            for row in csv_rows(path) if float(row["limiar_m"]) == EVENT_LEVEL]


def opportunities(level, events):
    dates = set(level)
    occupied = {start + offset * DAY for start, end in events
                for offset in range((end - start).days + 2)}
    eligible = dates - occupied
    preventive = {t for t in eligible if level[t] <= EVENT_LEVEL}
    onsets = {start for start, _ in events}
    positive = {s - n * DAY for s in onsets for n in range(1, HORIZON + 1)}
    negative = preventive - positive
    timely = {}
    for onset in sorted(onsets):
        history = {onset - n * DAY for n in range(1, HORIZON + 1)}
        if min(dates) <= onset <= max(dates) and history <= dates and history & eligible:
            timely[onset] = {onset - n * DAY for n in range(LEAD, HORIZON + 1)} & preventive
    return eligible, negative, timely


def calibrate(scores, negative, allowed):
    ordered = sorted((scores[t] for t in negative), reverse=True)
    if allowed >= len(ordered):
        return math.nextafter(min(scores.values()), -math.inf)
    return ordered[allowed]


def evaluate(dev_path, repository, output):
    inputs = repository / "source_experiment" / "dados_individuais"
    events = load_events(inputs / "F8_G2_EPISODIOS_CATALOGO.csv")
    # All development outcomes mature within the selected hydrological years.
    dev = load_predictions(dev_path, DEVELOPMENT_START, DEVELOPMENT_END - HORIZON * DAY)
    folds = {t.year + int(t.month >= 10) for t in dev[PERSISTENCE]}
    if folds != set(range(2017, 2023)):
        raise ValueError("Forecasts must cover all six development folds")
    test = load_predictions(inputs / "F7_PREVISOES_PAREADAS_MAX_P1.csv", TEST_START, TEST_END)
    if not dev.keys() <= test.keys():
        raise ValueError("A development model or seed has no matching test run")
    dev_dates, dev_negative, _ = opportunities(dev[PERSISTENCE], events)
    test_dates, test_negative, timely = opportunities(test[PERSISTENCE], events)
    if len(test_dates) != REFERENCE_DATES or len(timely) != 10:
        raise ValueError("Evaluation cohort differs from the reported P1 cohort")
    if not dev_negative:
        raise ValueError("The development period has no eligible negative dates")
    records = []
    for (model, seed), scores in sorted(dev.items()):
        external = test[model, seed]
        for m in BUDGETS:
            allowed = m * len(dev_dates) // REFERENCE_DATES
            w = calibrate(scores, dev_negative, allowed)
            retained = sum(scores[t] > w for t in dev_negative)
            if retained > allowed:
                raise ArithmeticError("Development budget exceeded")
            false = sum(external[t] > w for t in test_negative)
            covered = sum(any(external[t] > w for t in window) for window in timely.values())
            records.append(dict(model=model, seed=seed, budget_per_1280=m, trigger_m=w,
                                dev_dates=len(dev_dates), dev_allowed=allowed, dev_false=retained,
                                test_dates=len(test_dates), test_false=false,
                                test_F=100 * false / len(test_dates), test_episodes=len(timely),
                                test_covered=covered, test_C7=covered / len(timely)))
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("development_csv", type=Path)
    parser.add_argument("repository", type=Path)
    parser.add_argument("output_csv", type=Path)
    args = parser.parse_args()
    evaluate(args.development_csv, args.repository, args.output_csv)
