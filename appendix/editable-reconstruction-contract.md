# Editable Reconstruction Contract

Apply this contract when converting an existing chart into editable PowerPoint objects.

## Evidence

- Use the reference for visible layout, geometry, hierarchy, order, text placement, and style.
- Use data for values and semantic corroboration when it is compatible with the reference. Do not silently replace a visible structure with a more convenient data-derived structure.
- Use generating code as geometric evidence only after verifying that its render matches the supplied reference.
- Record meaningful conflicts and uncertainty; do not attach unsupported confidence scores.

## Editability

- Keep visible marks and readable text independently editable when practical.
- Name important objects by semantic role. Use stable hierarchical names for panels, chart components, series, hierarchy nodes, marks, labels, and annotations.
- Group objects according to editing intent, not merely their PDF drawing order. Keep a `chart-spec.json` mapping when a flattened vector source cannot be mapped fully inside PowerPoint.
- Distinguish technical editability from discoverable editability: an unnamed collection of hundreds of selectable paths is not sufficient when source semantics are available.
- Degrade locally: an irreducible element may use a documented vector or raster fallback, but it must not force the whole chart to become a screenshot.
- Do not place the source image over the reconstructed chart to simulate fidelity.

## Validation

- Render at the source aspect ratio and inspect the result at full size.
- Compare structure, major geometry, label placement, palette, and whitespace in that order.
- Check representative objects for independent editability and run an overflow check.
- Run `../scripts/audit_pptx_editability.py`. Review embedded media, generic-name ratio, semantic-name examples, and group count; do not claim semantic editability when the audit contradicts it.
- Report only checks that were actually performed. A pending check is not a pass.

For a clean evaluation, construct the result in a fresh work directory without importing geometry or labels from an earlier PPTX.
