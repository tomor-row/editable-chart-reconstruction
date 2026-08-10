# Sunburst and Hierarchical Radial Charts

## Recover semantics first

- Identify the center meaning, ring meanings, hierarchy depth, parent order, visible labels, aggregation such as `Other`, and start direction.
- Recover each ring independently, then reconcile children with visually established parent spans.
- Use labels and hierarchy as semantic evidence. Do not treat text as only image noise, and do not assume that a dataset reproduces visible ordering or aggregation.

## Choose the lightest geometry method

1. Prefer verified generating code and its data. Run an isolated copy, compare its render with the reference, then extract wedge paths, hierarchy, colors, text positions, and rotations from the plotting objects. For Matplotlib, inspect `Axes.patches`, `Axes.texts`, `Wedge`, and `PathPatch`; when custom paths are used, capture the function inputs before path construction.
2. When matching code cannot be rerun because its data or environment is unavailable, inspect vector PDF/SVG geometry and source code together. Mark this as unverified regeneration, but do not fall back to raster segmentation when the supplied vector artifact already contains paths and text.
3. For a clear raster reference, let the model identify visible segment order, labels, parents, and approximate boundaries. Preserve unresolved spans instead of forcing a category count.
4. When the circular layout makes inspection difficult, optionally run `../scripts/unwrap_radial_band.py` and let the model inspect the unwrapped ring. Use `../scripts/model_intervals_to_review.py` only to convert model-identified pixel positions into angles.
5. Use `../scripts/segment_radial_intervals.py` or `../scripts/detect_radial_boundaries.py` only as candidate evidence. Their color regions and edge counts are not semantic segment counts.
6. For text-heavy images, an optional binary mask from `../scripts/suppress_radial_text.py` may help edge diagnostics. Never use its inpainted preview as reconstruction evidence.

## Review intervals

- Distinguish a true narrow sector, a visible gap with area, a boundary stroke, a rounded end, and a text artifact.
- Do not merge close edges by distance alone. Inspect the source or an extracted interval cutout.
- Use `../scripts/render_radial_interval_review.py --regions-dir` when exact interval review is necessary. Reject the result if a proposed interval spans multiple visible categories, breaks at text, or lacks a matching fill region.
- Stop when unresolved intervals would change parent-child structure or major geometry. A raster-only reconstruction may remain an editable approximation.

## Construct and validate

- Preserve visible hierarchy, order, gap treatment, ring radii, start direction, and label association.
- Create radial text with `../scripts/radial_ppt_helpers.mjs`; for artifact-tool, rotation belongs in `position.rotation`.
- Compare the rendered center, rings, parent spans, representative narrow and wide sectors, labels, and silhouette. Validate full-ring structure before claiming success.
