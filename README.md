# Editable Chart Reconstruction

[English](README.md) | [简体中文](README.zh-CN.md)

A Codex skill for reconstructing charts and data graphics from images, PDFs, source code, or data as editable PowerPoint objects.

## Current status

The general reconstruction workflow and chart-family routing are implemented. End-to-end reconstruction has been tested on:

- a vector-PDF composite containing a sunburst chart and bar charts;
- several raster sunburst references used to evaluate radial-boundary recovery and its failure modes.

The skill contains guidance for Cartesian, scatter/bubble, pie/donut, sunburst, polar/radar, heatmap/treemap, and flow/network graphics. These additional families are supported by the workflow design but have not yet received the same depth of end-to-end regression testing. Treat them as implemented guidance pending broader validation, not as equally proven capabilities.

## Evidence strategy

Use the strongest source available, in this order:

1. verified generating code and data;
2. SVG or PDF vector geometry;
3. high-quality raster interpretation;
4. image detectors as optional diagnostic hints.

Raster-only reconstruction is an editable approximation when the source does not support exact recovery. The skill requires unresolved structural ambiguity to be reported rather than guessed.

## Editability

The output should be editable both technically and semantically. Important PowerPoint objects should have meaningful names and related objects should be grouped or mapped in `chart-spec.json`.

Audit a generated deck with:

```powershell
python scripts/audit_pptx_editability.py path\to\output.pptx --max-generic-ratio 0.5
```

## Layout

- `SKILL.md`: core workflow and routing rules
- `appendix/`: chart-family-specific reconstruction guidance
- `scripts/`: deterministic helpers and validation tools

## Known limitations

- Raster text, separators, and similarly colored adjacent regions can remain ambiguous, especially in dense sunburst charts.
- The included radial detectors are review aids, not authoritative reconstruction engines.
- Broader regression coverage is still needed for chart families beyond the tested sunburst-and-bar composite.

