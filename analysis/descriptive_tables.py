"""Render the notation, model descriptions and documentary evidence tables."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for name in ("notation", "models", "cases"):
    source = ROOT / "data" / "specifications" / (name + ".csv")
    with source.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    header, entries = rows[0], rows[1:]
    if any(len(row) != len(header) for row in entries):
        raise ValueError(f"Incomplete row in {source.name}")
    (ROOT / "tables" / (name + ".tex")).write_text(
        "".join(" & ".join(row) + r" \\" + "\n" for row in entries), encoding="utf-8")

