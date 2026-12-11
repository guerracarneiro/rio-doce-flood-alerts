#!/usr/bin/env python3
"""Rebuild the city gauge figure from its daily observations."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    subprocess.run([sys.executable, str(ROOT / "analysis" / "publication_figures.py"),
                    "--group", "city"], check=True)
