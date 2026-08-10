#!/usr/bin/env python3
"""Create a text-suppressed copy of a light-background radial chart.

The output is only preprocessing evidence for boundary detection. Dark pixels
inside selected annular bands are masked, lightly dilated, and replaced from
nearby pixels at the same radius. The source image remains authoritative.
Do not use this method for dark fills unless the mask is visually verified.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image


def parse_band(value: str) -> tuple[float, float]:
    try:
        inner, outer = (float(part) for part in value.split(":", 1))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("band must be INNER:OUTER") from exc
    if inner < 0 or outer <= inner:
        raise argparse.ArgumentTypeError("band requires 0 <= INNER < OUTER")
    return inner, outer


def annulus_mask(height: int, width: int, cx: float, cy: float, bands) -> np.ndarray:
    yy, xx = np.indices((height, width))
    radius = np.hypot(xx - cx, yy - cy)
    result = np.zeros((height, width), dtype=bool)
    for inner, outer in bands:
        result |= (radius >= inner) & (radius <= outer)
    return result


def dilate(mask: np.ndarray, pixels: int) -> np.ndarray:
    result = mask.copy()
    for _ in range(pixels):
        padded = np.pad(result, 1, mode="constant", constant_values=False)
        neighbors = [
            padded[dy:dy + result.shape[0], dx:dx + result.shape[1]]
            for dy in range(3) for dx in range(3)
        ]
        result = np.logical_or.reduce(neighbors)
    return result


def frequent_palette(source: np.ndarray, region: np.ndarray, dark_luma: float, size: int) -> np.ndarray:
    pixels = source[region].astype(float)
    luma = 0.2126 * pixels[:, 0] + 0.7152 * pixels[:, 1] + 0.0722 * pixels[:, 2]
    pixels = pixels[luma > dark_luma]
    quantized = (np.rint(pixels / 8) * 8).clip(0, 255).astype(np.uint8)
    colors, counts = np.unique(quantized, axis=0, return_counts=True)
    order = np.argsort(counts)[::-1][:size]
    palette = colors[order].astype(float)
    # Always preserve near-white separator evidence even when it is thin.
    return np.vstack([palette, np.array([[255.0, 255.0, 255.0]])])


def palette_distance(source: np.ndarray, palette: np.ndarray) -> np.ndarray:
    best = np.full(source.shape[:2], np.inf, dtype=float)
    rgb = source.astype(float)
    for color in palette:
        best = np.minimum(best, np.linalg.norm(rgb - color, axis=2))
    return best


def angular_replacement(source: np.ndarray, mask: np.ndarray, cx: float, cy: float, max_search_px: int) -> np.ndarray:
    height, width, _ = source.shape
    output = source.copy()
    ys, xs = np.nonzero(mask)
    for y, x in zip(ys.tolist(), xs.tolist()):
        dx, dy = x - cx, y - cy
        radius = math.hypot(dx, dy)
        if radius < 1:
            continue
        angle = math.atan2(dy, dx)
        candidates = []
        for distance in range(1, max_search_px + 1):
            delta = distance / radius
            for sign in (-1, 1):
                sx = int(round(cx + radius * math.cos(angle + sign * delta)))
                sy = int(round(cy + radius * math.sin(angle + sign * delta)))
                if 0 <= sx < width and 0 <= sy < height and not mask[sy, sx]:
                    candidates.append((distance, source[sy, sx].astype(float)))
        if not candidates:
            continue
        # Select the dominant nearby fill after coarse color quantization. This
        # avoids copying a surviving antialiased text pixel merely because it
        # is the nearest unmasked sample.
        colors = np.stack([color for _distance, color in candidates], axis=0)
        keys = (colors // 12).astype(int)
        unique, inverse, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
        dominant = int(np.argmax(counts))
        fill = np.median(colors[inverse == dominant], axis=0)
        output[y, x] = np.clip(fill, 0, 255).astype(np.uint8)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--center", nargs=2, type=float, metavar=("X", "Y"), required=True)
    parser.add_argument("--band", type=parse_band, action="append", required=True)
    parser.add_argument("--dark-luma", type=float, default=155, help="mask pixels at or below this luminance")
    parser.add_argument("--palette-size", type=int, default=128, help="number of frequent chart colors to preserve")
    parser.add_argument("--palette-distance", type=float, default=35, help="mask pixels farther than this from preserved colors")
    parser.add_argument("--dilate", type=int, default=1, help="mask dilation in pixels")
    parser.add_argument("--max-search-px", type=int, default=28, help="maximum same-radius angular search")
    parser.add_argument("--output", type=Path, required=True, help="visual preview only; never use as detector input")
    parser.add_argument("--mask-output", type=Path, required=True)
    parser.add_argument("--binary-mask-output", type=Path, help="white ignored pixels on black; use this with detect_radial_boundaries.py --ignore-mask")
    args = parser.parse_args()

    image = Image.open(args.image).convert("RGB")
    source = np.asarray(image, dtype=np.uint8)
    cx, cy = args.center
    region = annulus_mask(image.height, image.width, cx, cy, args.band)
    rgb = source.astype(float)
    luma = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
    palette = frequent_palette(source, region, args.dark_luma, args.palette_size)
    distance = palette_distance(source, palette)
    mask = region & ((luma <= args.dark_luma) | (distance >= args.palette_distance))
    mask = dilate(mask, max(0, args.dilate)) & region
    cleaned = angular_replacement(source, mask, cx, cy, args.max_search_px)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.mask_output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cleaned).save(args.output)
    mask_image = np.zeros_like(source)
    mask_image[mask] = np.array([255, 0, 255], dtype=np.uint8)
    preview = np.where(mask[:, :, None], (0.55 * source + 0.45 * mask_image).astype(np.uint8), source)
    Image.fromarray(preview).save(args.mask_output)
    if args.binary_mask_output:
        args.binary_mask_output.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray((mask.astype(np.uint8) * 255), mode="L").save(args.binary_mask_output)
    print(f"masked_pixels={int(mask.sum())} output={args.output}")


if __name__ == "__main__":
    main()
