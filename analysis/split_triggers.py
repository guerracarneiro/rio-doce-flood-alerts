"""Calibrate daily upstream triggers on the earlier P1 record and test on later floods."""
import csv
import json
from datetime import date
from pathlib import Path
from statistics import mean

from development_triggers import (
    BUDGETS, DAY, HORIZON, PERSISTENCE, REFERENCE_DATES,
    calibrate, load_events, load_predictions, opportunities,
)

ROOT = Path(__file__).resolve().parents[1]
CAL_START = date(2023, 1, 1)
CAL_END = date(2024, 9, 15)
TEST_START = date(2024, 10, 1)
TEST_END = date(2026, 9, 30)


def cohort(path, events, start, end, known_through):
    predictions = load_predictions(path, start, end)
    dates = predictions[PERSISTENCE].keys()
    if len(dates) != (end - start).days + 1:
        raise ValueError("Expected a forecast on each issue date")
    available = [(a, min(b, known_through)) for a, b in events if a <= known_through]
    eligible, negative, timely = opportunities(predictions[PERSISTENCE], available)
    return predictions, eligible, negative, timely


def save_csv(name, records):
    with (ROOT / "analysis" / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def main():
    data = ROOT / "source_experiment" / "dados_individuais"
    path = data / "F7_PREVISOES_PAREADAS_MAX_P1.csv"
    labels = json.loads((ROOT / "data/derived/analysis_metadata.json").read_text())["model_labels"]
    events = load_events(data / "F8_G2_EPISODIOS_CATALOGO.csv")
    cutoff = CAL_END + HORIZON * DAY
    assert cutoff == TEST_START - DAY
    cal, cal_dates, negatives, _ = cohort(path, events, CAL_START, CAL_END, cutoff)
    thresholds = {}
    for key, scores in cal.items():
        for m in BUDGETS:
            allowance = len(cal_dates) * m // REFERENCE_DATES
            w = calibrate(scores, negatives, allowance)
            used = sum(scores[t] > w for t in negatives)
            assert used <= allowance < sum(scores[t] >= w for t in negatives)
            thresholds[key, m] = (allowance, used, w)

    test, test_dates, test_neg, timely = cohort(path, events, TEST_START, TEST_END, TEST_END + HORIZON * DAY)
    assert test.keys() == cal.keys() and len(test) == 14 and len(labels) == 10
    assert (len(cal_dates), len(negatives)) == (577, 524)
    assert (len(test_dates), len(test_neg)) == (688, 614)
    assert [sum(s.year + (s.month >= 10) == y for s in timely) for y in (2025, 2026)] == [1, 5]
    assert len(timely) == 6 and all(timely.values())

    runs = []
    summary = []
    table = []
    for model, label in labels.items():
        cells = [label]
        seeds = sorted([seed for name, seed in test if name == model], key=int)
        for m in BUDGETS:
            subset = []
            for seed in seeds:
                key = (model, seed)
                allowance, used, w = thresholds[key, m]
                scores = test[key]
                covered = [s for s in sorted(timely) if any(scores[t] > w for t in timely[s])]
                false = sum(scores[t] > w for t in test_neg)
                row = dict(model=label, seed=seed, budget_per_1280=m, trigger_m=w,
                           calibration_dates=len(cal_dates), calibration_negatives=len(negatives),
                           calibration_budget=allowance, calibration_false=used,
                           test_dates=len(test_dates), test_negatives=len(test_neg),
                           test_false=false, test_F=100 * false / len(test_dates),
                           test_onsets=len(timely), test_covered=len(covered),
                           test_C7=len(covered) / len(timely),
                           timely_onsets="|".join(s.isoformat() for s in covered))
                runs.append(row)
                subset.append(row)
            coverage = mean(row["test_C7"] for row in subset)
            rate = mean(row["test_F"] for row in subset)
            summary.append(dict(model=label, budget_per_1280=m, n_runs=len(subset),
                                test_C7=coverage, test_F=rate))
            triggers = " / ".join(f"{row['trigger_m']:.3f}" for row in subset)
            cells.extend([triggers, f"{100 * coverage:.1f}", f"{rate:.2f}"])
        table.append(" & ".join(cells) + r" \\")
    save_csv("split_trigger_runs.csv", runs)
    save_csv("split_trigger_summary.csv", summary)
    (ROOT / "tables/split_triggers.tex").write_text("\n".join(table) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
