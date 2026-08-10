---
name: editable-chart-reconstruction
description: Reconstruct charts and data graphics from images or PDFs as editable PowerPoint objects. Use for bar, line, area, scatter, bubble, pie, donut, sunburst, polar, radar, heatmap, treemap, Sankey, network, and other chart-like figures when Codex must preserve visible structure, labels, hierarchy, palette, and layout while producing an editable PPTX. Also use when source data or generating code is available and must be verified against a visual reference.
---

# Editable Chart Reconstruction

Reconstruct the supplied chart as editable PowerPoint objects. Treat editability, visible structure, and honest uncertainty as primary requirements.

Read [the reconstruction contract](appendix/editable-reconstruction-contract.md), then read only the appendix matching the detected chart family.

## Select the evidence mode

- **Verified regeneration**: Prefer matching source code, SVG, PDF vectors, or data when its render agrees with the reference.
- **Image reconstruction**: Recover visible elements from the reference when no verified source geometry exists.
- **Data redraw**: Create a new chart from supplied data when visual reconstruction is not requested.

Record the selected mode. Never mix data-derived geometry into image reconstruction without identifying and resolving the conflict.

## Reconstruct

1. Inspect the reference at native resolution. Identify the chart family, plot region, axes or hierarchy, marks, labels, legend, annotations, palette, and reading order.
2. Build a semantic inventory before measuring fine geometry. Record what each visible object represents and which relationships must remain editable.
3. Choose the matching appendix and use its tools only when needed. Do not run radial, OCR, digitization, or segmentation workflows on unrelated chart families.
4. Recover geometry from the strongest available evidence. Let the model interpret chart semantics and labels; use scripts for deterministic coordinate conversion, rendering, and measurement. Do not ask either a vision model or a threshold detector to invent unsupported pixel precision.
5. Prototype representative marks and text before building the complete figure. Confirm that the chosen PowerPoint construction can reproduce the required geometry and editability.
6. Construct editable marks, text, axes, legends, and annotations. Use a documented local vector or raster fallback only for an element that cannot be represented practically.
7. Render and compare with the reference. Correct chart family, element count, hierarchy or series structure, major geometry, and label assignment before typography and minor styling.

## Make editing discoverable

- Name key PowerPoint objects by semantic role, not export order. Use stable names such as `panel-a/family/pick-and-hold`, `panel-b/bar/grasp`, `axis/x/log`, and `legend/series-1`.
- Group objects that users will move or restyle together while keeping individual marks selectable. Preserve parent-child or series membership in `chart-spec.json` when PowerPoint grouping cannot express it cleanly.
- Do not describe a deck as conveniently editable when important objects are named only `Shape 12`, `Freeform 7`, or `pdf-vector-042`. Run `scripts/audit_pptx_editability.py` and report its actual result.

## Stop conditions

- Stop and report uncertainty when an ambiguity would change the chart family, series count, hierarchy, category count, or major geometry.
- Do not convert detector candidates, OCR boxes, color regions, or model guesses directly into chart elements without visual reconciliation.
- Do not claim pixel-level fidelity for a raster-only source when the evidence does not support it.

## Deliver

Deliver the editable PPTX and a rendered preview. For nontrivial reconstructions, also deliver a concise chart specification and report the evidence used, unresolved ambiguities, local fallbacks, and checks actually performed.

## Chart-family appendices

- [Cartesian charts: bar, line, area, combo](appendix/cartesian.md)
- [Scatter, bubble, and quantitative plots](appendix/scatter-bubble.md)
- [Pie and donut](appendix/donut-pie.md)
- [Sunburst and hierarchical radial charts](appendix/sunburst.md)
- [Polar bar and radar](appendix/polar-radar.md)
- [Heatmap and treemap](appendix/heatmap-treemap.md)
- [Flow and network diagrams](appendix/flow-network.md)
