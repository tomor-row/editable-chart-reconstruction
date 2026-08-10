#!/usr/bin/env python3
"""Segment a radial band from its text-resistant dominant angular colors."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image


def parse_band(value):
    inner, outer = (float(part) for part in value.split(":", 1))
    return inner, outer


def dominant_fill(column):
    coarse = (np.rint(column.astype(float) / 8.0) * 8.0).clip(0, 255).astype(np.uint8)
    colors, counts = np.unique(coarse, axis=0, return_counts=True)
    return colors[int(np.argmax(counts))]


def color_distance(a, b):
    return float(np.linalg.norm(np.asarray(a, dtype=float) - np.asarray(b, dtype=float)))


def make_runs(fills, step, threshold):
    runs = []
    current = {"start": 0, "colors": [fills[0]]}
    for index in range(1, len(fills)):
        reference = np.median(np.stack(current["colors"][-7:]), axis=0)
        if color_distance(fills[index], reference) <= threshold:
            current["colors"].append(fills[index])
        else:
            current["end"] = index
            runs.append(current)
            current = {"start": index, "colors": [fills[index]]}
    current["end"] = len(fills)
    runs.append(current)

    # Join circular first/last runs when they represent the same fill.
    if len(runs) > 1:
        first_color = np.median(np.stack(runs[0]["colors"]), axis=0)
        last_color = np.median(np.stack(runs[-1]["colors"]), axis=0)
        if color_distance(first_color, last_color) <= threshold:
            merged = {"start": runs[-1]["start"], "end": runs[0]["end"], "colors": runs[-1]["colors"] + runs[0]["colors"], "wrap": True}
            runs = [merged] + runs[1:-1]

    output = []
    for run in runs:
        start = run["start"] * step
        end = run["end"] * step
        width = ((end - start) % 360.0) if run.get("wrap") else (end - start)
        color = np.median(np.stack(run["colors"]), axis=0)
        output.append({
            "start_edge_deg": round(float(start % 360), 3),
            "end_edge_deg": round(float(end % 360), 3),
            "angular_width_deg": round(float(width), 3),
            "median_rgb": [int(round(value)) for value in color],
        })
    return output


def classify_runs(runs, separator_max_width):
    for run in runs:
        color = np.asarray(run["median_rgb"], dtype=float)
        luma = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
        chroma = float(color.max() - color.min())
        repeated_thin_color = sum(
            other["angular_width_deg"] <= separator_max_width
            and color_distance(color, other["median_rgb"]) <= 20
            for other in runs
        ) >= 2
        white_like = luma >= 238 and chroma <= 18
        dark_background_like = luma <= 20
        width = run["angular_width_deg"]
        is_separator = (
            (width <= separator_max_width and (white_like or repeated_thin_color))
            or (width <= 5.0 and white_like)
            or (width <= 8.0 and dark_background_like)
        )
        run["role"] = "separator" if is_separator else "sector"
        run["role_confidence"] = "suggested"
    return runs


def merge_antialias_runs(runs, max_width=0.6):
    """Absorb tiny colored transition bands while preserving white/black gaps."""
    changed = True
    while changed and len(runs) > 2:
        changed = False
        for index, run in enumerate(runs):
            color = np.asarray(run["median_rgb"], dtype=float)
            luma = 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]
            chroma = float(color.max() - color.min())
            background_like = (luma >= 238 and chroma <= 18) or luma <= 20
            if run["angular_width_deg"] > max_width or background_like:
                continue
            previous = runs[(index - 1) % len(runs)]
            following = runs[(index + 1) % len(runs)]
            if color_distance(color, previous["median_rgb"]) <= color_distance(color, following["median_rgb"]):
                previous["end_edge_deg"] = run["end_edge_deg"]
                previous["angular_width_deg"] = round(previous["angular_width_deg"] + run["angular_width_deg"], 3)
            else:
                following["start_edge_deg"] = run["start_edge_deg"]
                following["angular_width_deg"] = round(following["angular_width_deg"] + run["angular_width_deg"], 3)
            runs.pop(index)
            changed = True
            break
    return runs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--center", nargs=2, type=float, required=True)
    parser.add_argument("--band", type=parse_band, required=True)
    parser.add_argument("--angle-step", type=float, default=0.1)
    parser.add_argument("--radial-step", type=float, default=1.0)
    parser.add_argument("--color-threshold", type=float, default=22.0)
    parser.add_argument("--separator-max-width", type=float, default=3.5)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    image = Image.open(args.image).convert("RGB")
    source = np.asarray(image, dtype=np.uint8)
    cx, cy = args.center
    inner, outer = args.band
    angles_deg = np.arange(0.0, 360.0, args.angle_step)
    radii = np.arange(inner, outer + 0.001, args.radial_step)
    angles = np.deg2rad(angles_deg - 90.0)
    xs = np.rint(cx + np.cos(angles)[:, None] * radii[None, :]).astype(int)
    ys = np.rint(cy + np.sin(angles)[:, None] * radii[None, :]).astype(int)
    valid = (xs >= 0) & (xs < image.width) & (ys >= 0) & (ys < image.height)
    fills = []
    for index in range(len(angles_deg)):
        fills.append(dominant_fill(source[ys[index, valid[index]], xs[index, valid[index]]]))
    runs = make_runs(np.stack(fills), args.angle_step, args.color_threshold)
    runs = classify_runs(merge_antialias_runs(runs), args.separator_max_width)
    payload = {
        "center": {"x": cx, "y": cy},
        "bands": [{"inner_radius": inner, "outer_radius": outer, "intervals": runs}],
        "settings": {"angle_step": args.angle_step, "color_threshold": args.color_threshold, "separator_max_width": args.separator_max_width},
        "review_required": True,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"intervals={len(runs)} sectors={sum(r['role']=='sector' for r in runs)} separators={sum(r['role']=='separator' for r in runs)}")


if __name__ == "__main__":
    main()
