#!/usr/bin/env python3
"""
Walk a directory of run folders, and for each one pull:
  - total instances + total area  from cell_usage.rpt
  - total power                   from power.rpt  (Subtotal row, Total column)

Usage:
    python collect_reports.py /path/to/runs
    python collect_reports.py /path/to/runs -o summary.csv
    python collect_reports.py /path/to/runs --recursive
"""

import argparse
import csv
import re
import sys
from pathlib import Path

# matches ints, floats and scientific notation (3.60142e-04)
NUM = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"

CELL_FILE = "cell_usage.rpt"
POWER_FILE = "power.rpt"


def parse_cell_usage(path):
    """Return (instances, area) from the 'total' line of a cell usage report."""
    total_line = None
    for line in path.read_text(errors="replace").splitlines():
        if line.strip().lower().startswith("total"):
            total_line = line  # keep the last one

    if total_line is None:
        return None, None

    nums = re.findall(NUM, total_line)
    if len(nums) < 2:
        return None, None

    # total <instances> <area> <area %>
    return int(float(nums[0])), float(nums[1])


def parse_power(path):
    """Return total power from the 'Subtotal' row (Total column) of a power report."""
    subtotal_line = None
    fallback_line = None
    for line in path.read_text(errors="replace").splitlines():
        stripped = line.strip().lower()
        if stripped.startswith("subtotal"):
            subtotal_line = line
        elif stripped.startswith("total"):
            fallback_line = line

    line = subtotal_line or fallback_line
    if line is None:
        return None

    nums = re.findall(NUM, line)
    if len(nums) < 4:
        return None

    # leakage, internal, switching, total, [row %]
    return float(nums[3])


def collect(root, recursive=False):
    rows = []
    if recursive:
        # any folder that contains at least one of the two reports
        folders = sorted({p.parent for p in root.rglob("*.rpt")
                          if p.name in (CELL_FILE, POWER_FILE)})
    else:
        folders = sorted(p for p in root.iterdir() if p.is_dir())

    for folder in folders:
        row = {
            "design": folder.name,
            "instances": None,
            "area": None,
            "total_power": None,
        }

        cell_path = folder / CELL_FILE
        if cell_path.is_file():
            try:
                row["instances"], row["area"] = parse_cell_usage(cell_path)
            except Exception as e:
                print(f"warning: could not parse {cell_path}: {e}", file=sys.stderr)
        else:
            print(f"warning: no {CELL_FILE} in {folder}", file=sys.stderr)

        power_path = folder / POWER_FILE
        if power_path.is_file():
            try:
                row["total_power"] = parse_power(power_path)
            except Exception as e:
                print(f"warning: could not parse {power_path}: {e}", file=sys.stderr)
        else:
            print(f"warning: no {POWER_FILE} in {folder}", file=sys.stderr)

        rows.append(row)

    return rows


def fmt(v, spec=""):
    return "-" if v is None else format(v, spec)


def main():
    ap = argparse.ArgumentParser(description="Summarize cell usage and power reports.")
    ap.add_argument("directory", type=Path, help="directory containing the run folders")
    ap.add_argument("-o", "--output", type=Path, help="write results to this CSV file")
    ap.add_argument("-r", "--recursive", action="store_true",
                    help="search subdirectories at any depth for the reports")
    args = ap.parse_args()

    if not args.directory.is_dir():
        ap.error(f"{args.directory} is not a directory")

    rows = collect(args.directory, args.recursive)
    if not rows:
        print("No folders found.", file=sys.stderr)
        return 1

    width = max(len(r["design"]) for r in rows + [{"design": "Design"}])
    print(f"{'Design':<{width}}  {'Instances':>10}  {'Area':>14}  {'Power (W)':>14}")
    print("-" * (width + 44))
    for r in rows:
        print(f"{r['design']:<{width}}  {fmt(r['instances'], '>10,d'):>10}  "
              f"{fmt(r['area'], '>14,.3f'):>14}  {fmt(r['total_power'], '>14.5e'):>14}")

    if args.output:
        with args.output.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["design", "instances", "area", "total_power"])
            w.writeheader()
            w.writerows(rows)
        print(f"\nWrote {args.output}")

    return 0


if __name__ == "__main__":
    sys.exit(main())