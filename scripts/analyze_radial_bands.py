#!/usr/bin/env python3
"""Detect candidate angular boundaries in one or more radial image bands.

This tool intentionally produces reviewable evidence rather than semantic labels.
It uses robust color samples across each band, smooths the angular signal, and
marks persistent color changes. Text and antialiasing can still create false
positives, so the diagnostic image must be inspected before construction.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def parse_band(value: str) -> tuple[float, float]:
    try:
        inner, outer = (float(part) for part in value.split(":", 1))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("band must be INNER:OUTER") from exc
    if inner < 0 or outer <= inner:
        raise argparse.ArgumentTypeError("band requires 0 <= INNER < OUTER")
    return inner, outer


def circular_smooth(values: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return values
    result = np.zeros_like(values, dtype=float)
    width = 2 * radius + 1
    for offset in range(-radius, radius + 1):
        result += np.roll(values, offset, axis=0)
    return result / width


def sample_band(rgb: np.ndarray, cx: float, cy: float, band: tuple[float, float], samples: int) -> np.ndarray:
    height, width, _ = rgb.shape
    angles = np.arange(3600, dtype=float) / 10.0
    radii = np.linspace(band[0], band[1], samples + 2)[1:-1]
    radians = np.deg2rad(angles - 90.0)
    collected = []
    for radius in radii:
        xs = np.rint(cx + radius * np.cos(radians)).astype(int)
        ys = np.rint(cy + radius * np.sin(radians)).astype(int)
        valid = (xs >= 0) & (xs < width) & (ys >= 0) & (ys < height)
        row = np.full((angles.size, 3), np.nan)
        row[valid] = rgb[ys[valid], xs[valid], :3]
        collected.append(row)
    return np.nanmedian(np.stack(collected, axis=1), axis=1)


def candidate_boundaries(colors: np.ndarray, smooth_deg: float, threshold: float, min_separation_deg: float):
    radius = max(0, round(smooth_deg * 10))
    smoothed = circular_smooth(colors, radius)
    delta = np.linalg.norm(smoothed - np.roll(smoothed, 1, axis=0), axis=1)
    above = delta >= threshold
    groups = []
    start = None
    for idx in range(len(above) + 1):
        active = bool(above[idx % len(above)]) if idx < len(above) else False
        if active and start is None:
            start = idx
        elif not active and start is not None:
            groups.append((start, idx))
            start = None
    peaks = []
    for lo, hi in groups:
        region = np.arange(lo, hi) % len(delta)
        peak = int(region[np.argmax(delta[region])])
        peaks.append((peak / 10.0, float(delta[peak])))
    peaks.sort(key=lambda item: item[1], reverse=True)
    selected = []
    for angle, strength in peaks:
        distance = lambda other: abs((angle - other + 180) % 360 - 180)
        if all(distance(existing[0]) >= min_separation_deg for existing in selected):
            selected.append((angle, strength))
    return sorted(selected), delta


def draw_diagnostic(image: Image.Image, cx: float, cy: float, bands, results, output: Path):
    canvas = image.convert("RGB")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    palette = ["#E53935", "#1565C0", "#2E7D32", "#8E24AA"]
    for band_index, ((inner, outer), boundaries) in enumerate(zip(bands, results)):
        color = palette[band_index % len(palette)]
        draw.ellipse((cx - inner, cy - inner, cx + inner, cy + inner), outline=color, width=1)
        draw.ellipse((cx - outer, cy - outer, cx + outer, cy + outer), outline=color, width=1)
        for number, (angle, _strength) in enumerate(boundaries, 1):
            rad = math.radians(angle - 90)
            x0, y0 = cx + inner * math.cos(rad), cy + inner * math.sin(rad)
            x1, y1 = cx + outer * math.cos(rad), cy + outer * math.sin(rad)
            draw.line((x0, y0, x1, y1), fill=color, width=2)
            draw.text((x1 + 3, y1 + 3), f"{band_index + 1}.{number}", fill=color, font=font)
    canvas.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--center", nargs=2, type=float, metavar=("X", "Y"), required=True)
    parser.add_argument("--band", type=parse_band, action="append", required=True, help="INNER:OUTER; repeat per ring")
    parser.add_argument(
        "--expected-min-boundaries",
        type=int,
        action="append",
        help="Conservative visible minimum for the matching --band; repeat once per band",
    )
    parser.add_argument("--radial-samples", type=int, default=11)
    parser.add_argument("--smooth-deg", type=float, default=0.35)
    parser.add_argument("--threshold", type=float, default=4.0, help="RGB change threshold after smoothing")
    parser.add_argument("--min-separation-deg", type=float, default=0.8)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--diagnostic", type=Path, required=True)
    args = parser.parse_args()

    expected = args.expected_min_boundaries or [0] * len(args.band)
    if len(expected) != len(args.band):
        parser.error("provide exactly one --expected-min-boundaries for each --band")
    if any(value < 0 for value in expected):
        parser.error("--expected-min-boundaries cannot be negative")

    image = Image.open(args.image).convert("RGB")
    rgb = np.asarray(image, dtype=float)
    cx, cy = args.center
    all_boundaries = []
    payload_bands = []
    usable = True
    warnings = []
    for band_index, band in enumerate(args.band):
        colors = sample_band(rgb, cx, cy, band, args.radial_samples)
        boundaries, delta = candidate_boundaries(colors, args.smooth_deg, args.threshold, args.min_separation_deg)
        if len(boundaries) < expected[band_index]:
            usable = False
            warnings.append(
                f"band {band_index + 1}: detected {len(boundaries)} candidates, "
                f"below expected minimum {expected[band_index]}; correct center/band before tuning sensitivity"
            )
        all_boundaries.append(boundaries)
        payload_bands.append({
            "inner_radius": band[0],
            "outer_radius": band[1],
            "candidate_boundaries": [
                {"angle_deg_clockwise_from_top": round(angle, 3), "strength": round(strength, 3)}
                for angle, strength in boundaries
            ],
            "max_signal": round(float(np.nanmax(delta)), 3),
            "expected_min_boundaries": expected[band_index],
            "band_usable": len(boundaries) >= expected[band_index],
        })

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.diagnostic.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps({
        "image": str(args.image.resolve()),
        "image_size": {"width": image.width, "height": image.height},
        "center": {"x": cx, "y": cy},
        "settings": {
            "radial_samples": args.radial_samples,
            "smooth_deg": args.smooth_deg,
            "threshold": args.threshold,
            "min_separation_deg": args.min_separation_deg,
        },
        "bands": payload_bands,
        "analysis_usable": usable,
        "warnings": warnings,
        "review_required": True,
    }, indent=2), encoding="utf-8")
    draw_diagnostic(image, cx, cy, args.band, all_boundaries, args.diagnostic)
    if not usable:
        raise SystemExit("analysis unusable: " + "; ".join(warnings))


if __name__ == "__main__":
    main()
