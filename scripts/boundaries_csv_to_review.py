#!/usr/bin/env python3
"""Convert reviewed edge angles into an all-sector interval review JSON."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def parse_ring(value):
    name, inner, outer = value.split(":")
    return name, float(inner), float(outer)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--center", nargs=2, type=float, required=True)
    parser.add_argument("--ring", action="append", type=parse_ring, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    grouped = {name: [] for name, _inner, _outer in args.ring}
    with args.csv.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["ring"] in grouped:
                grouped[row["ring"]].append(float(row["angle_deg_clockwise_from_top"]))
    bands = []
    for name, inner, outer in args.ring:
        angles = sorted(set(grouped[name]))
        intervals = []
        for index, start in enumerate(angles):
            intervals.append({
                "start_edge_deg": start,
                "end_edge_deg": angles[(index + 1) % len(angles)],
                "role": "sector",
            })
        bands.append({"name": name, "inner_radius": inner, "outer_radius": outer, "intervals": intervals})
    payload = {"center": {"x": args.center[0], "y": args.center[1]}, "bands": bands}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
