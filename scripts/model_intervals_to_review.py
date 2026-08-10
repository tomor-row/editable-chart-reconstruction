#!/usr/bin/env python3
"""Convert model-identified x intervals on an unwrapped ring to angle intervals."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model_json", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = json.loads(args.model_json.read_text(encoding="utf-8"))
    width = float(source["unwrap_width_px"])
    intervals = []
    for item in source["intervals"]:
        converted = dict(item)
        converted["start_edge_deg"] = round(float(item["start_x_px"]) / width * 360.0, 3)
        converted["end_edge_deg"] = round(float(item["end_x_px"]) / width * 360.0, 3)
        converted.pop("start_x_px")
        converted.pop("end_x_px")
        intervals.append(converted)
    payload = {
        "center": source["center"],
        "bands": [{"inner_radius": source["inner_radius"], "outer_radius": source["outer_radius"], "intervals": intervals}],
        "source": "model identification on unwrapped source",
        "review_required": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
