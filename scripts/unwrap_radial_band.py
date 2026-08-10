#!/usr/bin/env python3
"""Unwrap a radial band and derive a dominant-fill strip across angles."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def parse_band(value: str):
    inner, outer = (float(part) for part in value.split(":", 1))
    if inner < 0 or outer <= inner:
        raise argparse.ArgumentTypeError("band requires 0 <= INNER < OUTER")
    return inner, outer


def dominant_fill(column: np.ndarray) -> np.ndarray:
    """Return the modal coarse color; text normally occupies a minority of radii."""
    coarse = (np.rint(column.astype(float) / 8.0) * 8.0).clip(0, 255).astype(np.uint8)
    colors, counts = np.unique(coarse, axis=0, return_counts=True)
    return colors[int(np.argmax(counts))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--center", nargs=2, type=float, required=True)
    parser.add_argument("--band", type=parse_band, required=True)
    parser.add_argument("--angle-step", type=float, default=0.2)
    parser.add_argument("--radial-step", type=float, default=1.0)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile-output", type=Path, required=True)
    parser.add_argument("--json", type=Path, required=True)
    args = parser.parse_args()

    source_image = Image.open(args.image).convert("RGB")
    source = np.asarray(source_image, dtype=np.uint8)
    height, width, _ = source.shape
    cx, cy = args.center
    inner, outer = args.band
    angles_deg = np.arange(0.0, 360.0, args.angle_step)
    radii = np.arange(inner, outer + 0.001, args.radial_step)
    angles = np.deg2rad(angles_deg - 90.0)
    xs = np.rint(cx + np.cos(angles)[:, None] * radii[None, :]).astype(int)
    ys = np.rint(cy + np.sin(angles)[:, None] * radii[None, :]).astype(int)
    valid = (xs >= 0) & (xs < width) & (ys >= 0) & (ys < height)
    polar = np.full((len(angles_deg), len(radii), 3), 255, dtype=np.uint8)
    polar[valid] = source[ys[valid], xs[valid]]

    fills = np.stack([dominant_fill(polar[index, valid[index]]) for index in range(len(angles_deg))])
    # Arrange radius vertically and angle horizontally. Top is outer radius.
    unwrapped = np.transpose(polar[:, ::-1, :], (1, 0, 2))
    profile = np.repeat(fills[None, :, :], 64, axis=0)

    # Mark large changes in the fill strip without converting them into sectors.
    change = np.linalg.norm(fills.astype(float) - np.roll(fills.astype(float), 1, axis=0), axis=1)
    threshold = max(18.0, float(np.percentile(change, 92)))
    change_indices = np.flatnonzero(change >= threshold)
    profile_image = Image.fromarray(profile)
    draw = ImageDraw.Draw(profile_image)
    for index in change_indices.tolist():
        draw.line((index, 0, index, 63), fill=(255, 0, 255), width=1)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.profile_output.parent.mkdir(parents=True, exist_ok=True)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(unwrapped).save(args.output)
    profile_image.save(args.profile_output)
    args.json.write_text(json.dumps({
        "image": str(args.image.resolve()),
        "center": {"x": cx, "y": cy},
        "band": {"inner": inner, "outer": outer},
        "angle_step_deg": args.angle_step,
        "profile_change_threshold": round(threshold, 3),
        "profile_change_angles_deg": [round(float(index * args.angle_step), 3) for index in change_indices],
        "review_required": True,
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
