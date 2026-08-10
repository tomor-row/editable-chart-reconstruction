#!/usr/bin/env python3
"""Detect radial-chart boundaries using color-agnostic, cross-radius evidence.

The detector does not assume white separators. It combines persistent angular
edges across a ring's radial thickness, agreement across radial sub-bands,
left/right fill contrast, and optional separator-color evidence. Text usually
occupies only part of a ring thickness and therefore receives low persistence.
The output remains candidate evidence and must be reviewed against the source.
"""

from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ANGLE_STEP = 0.1
ANGLE_COUNT = int(360 / ANGLE_STEP)


def nanmedian_quiet(values: np.ndarray, axis=None) -> np.ndarray:
    """Return nanmedian without noisy warnings for fully masked slices."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return np.nanmedian(values, axis=axis)


def parse_band(value: str) -> tuple[float, float]:
    try:
        inner, outer = (float(part) for part in value.split(":", 1))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("band must be INNER:OUTER") from exc
    if inner < 0 or outer <= inner:
        raise argparse.ArgumentTypeError("band requires 0 <= INNER < OUTER")
    return inner, outer


def polar_sample(rgb: np.ndarray, cx: float, cy: float, band: tuple[float, float], radial_step: float) -> np.ndarray:
    height, width, _ = rgb.shape
    radii = np.arange(band[0], band[1] + 0.001, radial_step)
    angles = np.deg2rad(np.arange(ANGLE_COUNT) * ANGLE_STEP - 90.0)
    xs = np.rint(cx + np.cos(angles)[:, None] * radii[None, :]).astype(int)
    ys = np.rint(cy + np.sin(angles)[:, None] * radii[None, :]).astype(int)
    valid = (xs >= 0) & (xs < width) & (ys >= 0) & (ys < height)
    sampled = np.full((ANGLE_COUNT, len(radii), 3), np.nan, dtype=float)
    sampled[valid] = rgb[ys[valid], xs[valid], :3]
    return sampled


def circular_smooth(signal: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0:
        return signal
    total = np.zeros_like(signal, dtype=float)
    for offset in range(-radius, radius + 1):
        total += np.roll(signal, offset)
    return total / (2 * radius + 1)


def robust_scale(signal: np.ndarray, low_q: float = 50, high_q: float = 97) -> np.ndarray:
    low = float(np.nanpercentile(signal, low_q))
    high = float(np.nanpercentile(signal, high_q))
    if high <= low + 1e-9:
        return np.zeros_like(signal, dtype=float)
    return np.clip((signal - low) / (high - low), 0, 1)


def longest_run_fraction(values: np.ndarray) -> np.ndarray:
    result = np.zeros(values.shape[0], dtype=float)
    for angle_index, row in enumerate(values):
        best = current = 0
        for active in row.tolist():
            if active:
                current += 1
                best = max(best, current)
            else:
                current = 0
        result[angle_index] = best / max(1, len(row))
    return result


def band_signals(polar: np.ndarray, side_offset_deg: float, subbands: int):
    offset = max(1, round(side_offset_deg / ANGLE_STEP))
    left = np.roll(polar, offset, axis=0)
    right = np.roll(polar, -offset, axis=0)
    color_change_by_radius = np.linalg.norm(left - right, axis=2)

    # Per-radius thresholds prevent a globally noisy text band from setting the
    # sensitivity for the whole ring. True radial boundaries recur across many
    # radii; text strokes usually do not.
    per_radius_threshold = np.nanpercentile(color_change_by_radius, 88, axis=0)
    per_radius_threshold = np.maximum(per_radius_threshold, 5.0)
    edge_map = color_change_by_radius >= per_radius_threshold[None, :]
    persistence = np.nanmean(edge_map, axis=1)
    continuity = longest_run_fraction(edge_map)

    color_change = nanmedian_quiet(color_change_by_radius, axis=1)
    center_to_left = np.linalg.norm(polar - left, axis=2)
    center_to_right = np.linalg.norm(polar - right, axis=2)
    separator = nanmedian_quiet(np.minimum(center_to_left, center_to_right), axis=1)

    radial_count = polar.shape[1]
    support_parts = []
    for indices in np.array_split(np.arange(radial_count), min(subbands, radial_count)):
        part = nanmedian_quiet(color_change_by_radius[:, indices], axis=1)
        threshold = max(5.0, float(np.nanpercentile(part, 88)))
        support_parts.append(part >= threshold)
    support = np.mean(np.stack(support_parts, axis=1), axis=1)

    return persistence, continuity, support, color_change, separator


def find_candidates(score: np.ndarray, threshold: float, min_separation_deg: float):
    smooth = circular_smooth(score, 2)
    local = (smooth >= np.roll(smooth, 1)) & (smooth > np.roll(smooth, -1)) & (smooth >= threshold)
    peaks = np.flatnonzero(local)
    ranked = sorted(peaks.tolist(), key=lambda idx: float(smooth[idx]), reverse=True)
    selected = []
    min_steps = max(1, round(min_separation_deg / ANGLE_STEP))
    for idx in ranked:
        circular_distance = lambda other: min(abs(idx - other), ANGLE_COUNT - abs(idx - other))
        if all(circular_distance(other) >= min_steps for other in selected):
            selected.append(idx)
    return sorted(selected), smooth


def confidence(score: float, persistence: float, continuity: float, support: float) -> str:
    if score >= 0.72 and continuity >= 0.45 and support >= 0.5:
        return "high"
    if score >= 0.5 and continuity >= 0.25 and (persistence >= 0.25 or support >= 0.4):
        return "medium"
    return "low"


def candidate_intervals(candidates: list[dict]) -> list[dict]:
    """Expose every between-edge interval so gaps cannot silently become sectors."""
    if len(candidates) < 2:
        return []
    angles = [float(item["angle_deg_clockwise_from_top"]) for item in candidates]
    intervals = []
    for index, start in enumerate(angles):
        end = angles[(index + 1) % len(angles)]
        width = (end - start) % 360.0
        intervals.append({
            "start_edge_deg": round(start, 3),
            "end_edge_deg": round(end, 3),
            "angular_width_deg": round(width, 3),
            "review_role": "unresolved",
            "allowed_roles": ["sector", "separator", "artifact"],
        })
    return intervals


def draw_diagnostic(image, cx, cy, bands, results, output):
    canvas = image.convert("RGB")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default()
    palette = ["#E53935", "#1565C0", "#2E7D32", "#8E24AA"]
    for band_index, ((inner, outer), candidates) in enumerate(zip(bands, results)):
        color = palette[band_index % len(palette)]
        draw.ellipse((cx - inner, cy - inner, cx + inner, cy + inner), outline=color, width=1)
        draw.ellipse((cx - outer, cy - outer, cx + outer, cy + outer), outline=color, width=1)
        for number, item in enumerate(candidates, 1):
            radians = math.radians(item["angle_deg_clockwise_from_top"] - 90)
            x0, y0 = cx + inner * math.cos(radians), cy + inner * math.sin(radians)
            x1, y1 = cx + outer * math.cos(radians), cy + outer * math.sin(radians)
            draw.line((x0, y0, x1, y1), fill=color, width=2)
            draw.text((x1 + 2, y1 + 2), f"{band_index + 1}.{number}", fill=color, font=font)
    canvas.save(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--center", nargs=2, type=float, metavar=("X", "Y"), required=True)
    parser.add_argument("--band", type=parse_band, action="append", required=True)
    parser.add_argument("--radial-step", type=float, default=2.0)
    parser.add_argument("--subbands", type=int, default=7)
    parser.add_argument("--side-offset-deg", type=float, default=0.45)
    parser.add_argument("--score-threshold", type=float, default=0.5)
    parser.add_argument("--min-separation-deg", type=float, default=0.9)
    parser.add_argument("--ignore-mask", type=Path, help="binary mask aligned to the source; white pixels are excluded without inpainting")
    parser.add_argument("--mask-threshold", type=int, default=127)
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--diagnostic", type=Path, required=True)
    args = parser.parse_args()

    if args.radial_step <= 0 or args.subbands < 1:
        parser.error("radial-step must be positive and subbands must be at least 1")

    image = Image.open(args.image).convert("RGB")
    rgb = np.asarray(image, dtype=float)
    ignore_image = None
    if args.ignore_mask:
        ignore_image = Image.open(args.ignore_mask).convert("L")
        if ignore_image.size != image.size:
            parser.error("ignore-mask dimensions must match the source image")
        ignore_image = np.asarray(ignore_image, dtype=np.uint8) > args.mask_threshold
    cx, cy = args.center
    payload_bands = []
    diagnostic_results = []

    for band in args.band:
        polar = polar_sample(rgb, cx, cy, band, args.radial_step)
        masked_fraction = 0.0
        if ignore_image is not None:
            ignore_rgb = np.repeat(ignore_image[:, :, None].astype(float) * 255.0, 3, axis=2)
            polar_ignore = polar_sample(ignore_rgb, cx, cy, band, args.radial_step)[:, :, 0] > 127
            masked_fraction = float(np.mean(polar_ignore))
            polar[polar_ignore] = np.nan
        persistence, continuity, support, color_change, separator = band_signals(polar, args.side_offset_deg, args.subbands)
        p_scaled = robust_scale(persistence, 45, 98)
        run_scaled = robust_scale(continuity, 50, 98)
        s_scaled = robust_scale(support, 45, 98)
        c_scaled = robust_scale(color_change, 50, 98)
        sep_scaled = robust_scale(separator, 55, 98)
        score = 0.18 * p_scaled + 0.42 * run_scaled + 0.20 * s_scaled + 0.16 * c_scaled + 0.04 * sep_scaled
        indices, smoothed_score = find_candidates(score, args.score_threshold, args.min_separation_deg)
        candidates = []
        for idx in indices:
            item = {
                "angle_deg_clockwise_from_top": round(idx * ANGLE_STEP, 3),
                "score": round(float(smoothed_score[idx]), 4),
                "radial_persistence": round(float(persistence[idx]), 4),
                "longest_continuous_fraction": round(float(continuity[idx]), 4),
                "subband_support": round(float(support[idx]), 4),
                "left_right_color_distance": round(float(color_change[idx]), 3),
                "separator_score": round(float(separator[idx]), 3),
            }
            item["confidence"] = confidence(item["score"], item["radial_persistence"], item["longest_continuous_fraction"], item["subband_support"])
            candidates.append(item)
        diagnostic_results.append(candidates)
        payload_bands.append({
            "inner_radius": band[0],
            "outer_radius": band[1],
            "ignored_sample_fraction": round(masked_fraction, 4),
            "candidate_count": len(candidates),
            "candidates": candidates,
            "between_edge_intervals": candidate_intervals(candidates),
        })

    payload = {
        "image": str(args.image.resolve()),
        "image_size": {"width": image.width, "height": image.height},
        "center": {"x": cx, "y": cy},
        "angle_convention": "degrees clockwise from top",
        "settings": {
            "angle_step_deg": ANGLE_STEP,
            "radial_step": args.radial_step,
            "subbands": args.subbands,
            "side_offset_deg": args.side_offset_deg,
            "score_threshold": args.score_threshold,
            "min_separation_deg": args.min_separation_deg,
            "ignore_mask": str(args.ignore_mask.resolve()) if args.ignore_mask else None,
        },
        "bands": payload_bands,
        "review_required": True,
    }
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.diagnostic.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    draw_diagnostic(image, cx, cy, args.band, diagnostic_results, args.diagnostic)
    print("candidate_counts=" + ",".join(str(item["candidate_count"]) for item in payload_bands))


if __name__ == "__main__":
    main()
