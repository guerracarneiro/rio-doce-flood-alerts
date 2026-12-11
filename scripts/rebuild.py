#!/usr/bin/env python3
"""Rebuild the article tables and figures from the records in this repository."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ANALYSES = (
    "descriptive_tables.py", "reproduce.py", "event_scores.py", "budget_summary.py",
    "split_triggers.py", "city_budget.py", "merge_sensitivity.py", "check_accuracy.py", "check_properties.py",
    "check_upstream.py", "check_gv.py",
)
FIGURES = (
    "timeline.py", "map/trace.py", "map/locator.py", "map/draw_map.py",
    "publication_figures.py", "historical_figure.py",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export-to", type=Path,
                        help="Copy regenerated tables and figures to an existing manuscript project.")
    args = parser.parse_args()
    if args.export_to and not (args.export_to / "main.tex").is_file():
        parser.error("Select a manuscript directory containing main.tex.")
    for program in ("pdflatex", "pdfimages", "pdftotext"):
        if not shutil.which(program):
            parser.error(f"Required executable not found on PATH: {program}")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for program in ANALYSES + FIGURES:
        print(f"Running {program}", flush=True)
        subprocess.run([sys.executable, "-B", str(ROOT / "analysis" / program)],
                       cwd=ROOT, env=env, check=True)
    if args.export_to:
        for directory in ("tables", "figures"):
            target = args.export_to / directory
            target.mkdir(exist_ok=True)
            for path in sorted((ROOT / directory).iterdir()):
                if path.is_file() and path.suffix in (".pdf", ".tex"):
                    shutil.copyfile(path, target / path.name)


if __name__ == "__main__":
    main()
