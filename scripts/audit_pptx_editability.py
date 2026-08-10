#!/usr/bin/env python3
"""Audit whether a PPTX is vector-editable and semantically discoverable."""

from __future__ import annotations

import argparse
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


GENERIC_NAME = re.compile(
    r"^(?:shape|freeform|rectangle|oval|line|textbox|text box|picture|image|group|pdf-vector)[ _-]*\d+$",
    re.IGNORECASE,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--max-generic-ratio", type=float, default=0.5)
    args = parser.parse_args()

    names: list[str] = []
    group_count = 0
    with zipfile.ZipFile(args.pptx) as archive:
        media_files = sorted(name for name in archive.namelist() if name.startswith("ppt/media/"))
        for member in archive.namelist():
            if not re.fullmatch(r"ppt/slides/slide\d+\.xml", member):
                continue
            root = ET.fromstring(archive.read(member))
            for element in root.iter():
                local = element.tag.rsplit("}", 1)[-1]
                if local == "cNvPr" and element.get("name"):
                    names.append(element.get("name", ""))
                elif local == "grpSp":
                    group_count += 1

    generic = [name for name in names if GENERIC_NAME.fullmatch(name.strip())]
    semantic = [name for name in names if name not in generic]
    ratio = len(generic) / max(1, len(names))
    payload = {
        "pptx": str(args.pptx.resolve()),
        "named_objects": len(names),
        "generic_names": len(generic),
        "generic_name_ratio": round(ratio, 4),
        "group_count": group_count,
        "embedded_media_count": len(media_files),
        "embedded_media": media_files,
        "generic_name_examples": generic[:12],
        "semantic_name_examples": semantic[:12],
        "passes_generic_name_threshold": ratio <= args.max_generic_ratio,
    }
    rendered = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(rendered, encoding="utf-8")
    print(rendered)
    if ratio > args.max_generic_ratio:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
