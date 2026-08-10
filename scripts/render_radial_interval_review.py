#!/usr/bin/env python3
"""Render reviewed radial interval roles over the unchanged source image."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


def arc_points(cx, cy, radius, start, end, steps=80):
    import math
    width = (end - start) % 360.0
    count = max(2, round(steps * width / 360.0))
    return [
        (cx + radius * math.cos(math.radians(start + width * i / count - 90)),
         cy + radius * math.sin(math.radians(start + width * i / count - 90)))
        for i in range(count + 1)
    ]


def annular_polygon(cx, cy, inner, outer, start, end):
    return arc_points(cx, cy, outer, start, end) + list(reversed(arc_points(cx, cy, inner, start, end)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("review", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--regions-dir", type=Path, help="write each reviewed interval as a transparent PNG cutout")
    args = parser.parse_args()

    source = Image.open(args.image).convert("RGBA")
    review = json.loads(args.review.read_text(encoding="utf-8"))
    overlay = Image.new("RGBA", source.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cx, cy = review["center"]["x"], review["center"]["y"]
    sector_colors = [(0, 120, 255, 65), (0, 190, 90, 65), (155, 80, 220, 65), (255, 150, 0, 65)]
    sector_index = 0
    region_index = 0
    for band in review["bands"]:
        inner, outer = band["inner_radius"], band["outer_radius"]
        for interval in band["intervals"]:
            role = interval["role"]
            polygon = annular_polygon(cx, cy, inner, outer, interval["start_edge_deg"], interval["end_edge_deg"])
            if role == "sector":
                draw.polygon(polygon, fill=sector_colors[sector_index % len(sector_colors)], outline=(0, 0, 0, 230), width=2)
                sector_index += 1
            elif role == "separator":
                # Preserve the source gap color. Draw only its two-edge outline.
                draw.polygon(polygon, fill=None, outline=(230, 0, 0, 255), width=3)
            else:
                draw.polygon(polygon, fill=(255, 165, 0, 80), outline=(255, 120, 0, 255), width=2)

            if args.regions_dir:
                mask = Image.new("L", source.size, 0)
                ImageDraw.Draw(mask).polygon(polygon, fill=255)
                cutout = Image.new("RGBA", source.size, (0, 0, 0, 0))
                cutout.paste(source, mask=mask)
                args.regions_dir.mkdir(parents=True, exist_ok=True)
                region_index += 1
                cutout.save(args.regions_dir / f"{region_index:02d}-{role}.png")
    result = Image.alpha_composite(source, overlay).convert("RGB")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result.save(args.output)


if __name__ == "__main__":
    main()
