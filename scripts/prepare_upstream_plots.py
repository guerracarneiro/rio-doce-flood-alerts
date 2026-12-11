#!/usr/bin/env python3
"""Rebuild the upstream figures and the archived policy profiles."""
import csv
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "derived"


def policy_profiles():
    with (DATA / "delivery_reliability.csv").open() as f:
        rows = list(csv.DictReader(f))
    profiles = []
    for lead in (1, 7):
        for loss in (0., .25):
            group = [r for r in rows if r["mode"] == "P1" and int(r["min_lead"]) == lead
                     and float(r["loss_probability"]) == loss]
            points = [(float(r["expected_false_per100"]), float(r["expected_coverage"])) for r in group]
            for record, (cost, coverage) in zip(group, points):
                dominated = any(x <= cost+1e-12 and y >= coverage-1e-12
                                and (x < cost-1e-12 or y > coverage+1e-12) for x,y in points)
                profiles.append(dict(min_lead=lead, loss_probability=loss, model=record["model"],
                                     policy=record["policy"], false_per100=cost, coverage=coverage,
                                     empirical_nondominated=not dominated))
    with (DATA / "pareto_profiles.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=profiles[0])
        writer.writeheader()
        writer.writerows(profiles)


if __name__ == "__main__":
    subprocess.run([sys.executable, str(ROOT / "analysis" / "publication_figures.py"),
                    "--group", "upstream"], check=True)
    policy_profiles()
