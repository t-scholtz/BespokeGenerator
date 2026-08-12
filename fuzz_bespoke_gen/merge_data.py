#!/usr/bin/env python3
"""
Merges all gate_count.csv files found under a results/ directory into a single CSV.
Each module becomes a column, with Version as the index.

Usage:
    python merge_gate_counts.py                        # looks for ./results
    python merge_gate_counts.py /path/to/results       # custom path
"""

import csv
import os
import sys
from pathlib import Path


def find_gate_csvs(results_dir: Path) -> dict[str, Path]:
    """Return {module_name: csv_path} for every gate_count.csv found."""
    found = {}
    for csv_path in sorted(results_dir.rglob("gate_count.csv")):
        module_name = csv_path.parent.name   # e.g. ALU, binSearch, Div …
        found[module_name] = csv_path
    return found


def read_gate_csv(csv_path: Path) -> dict[str, str]:
    """Return {version: gate_count} from a single gate_count.csv."""
    data = {}
    with open(csv_path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            data[row["Version"]] = row["Gate Count"]
    return data


def merge(results_dir: Path, output_path: Path) -> None:
    gate_csvs = find_gate_csvs(results_dir)
    if not gate_csvs:
        print(f"No gate_count.csv files found under: {results_dir}")
        sys.exit(1)

    print(f"Found {len(gate_csvs)} module(s): {', '.join(gate_csvs)}")

    # Collect all data: {version: {module: gate_count}}
    all_versions: set[str] = set()
    module_data: dict[str, dict[str, str]] = {}

    for module, csv_path in gate_csvs.items():
        module_data[module] = read_gate_csv(csv_path)
        all_versions.update(module_data[module].keys())

    # Sort versions numerically if possible, else lexicographically
    try:
        sorted_versions = sorted(all_versions, key=lambda v: int(v))
    except ValueError:
        sorted_versions = sorted(all_versions)

    modules = list(gate_csvs.keys())   # already sorted by find_gate_csvs

    with open(output_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Version"] + modules)
        for version in sorted_versions:
            row = [version] + [module_data[m].get(version, "") for m in modules]
            writer.writerow(row)

    print(f"Merged CSV written to: {output_path}")


if __name__ == "__main__":
    results_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("results")
    output_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("gate_counts_merged.csv")

    if not results_dir.exists():
        print(f"Error: directory not found: {results_dir}")
        sys.exit(1)

    merge(results_dir, output_path)