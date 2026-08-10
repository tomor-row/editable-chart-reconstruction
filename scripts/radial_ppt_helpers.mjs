/** Deterministic radial-label helpers for @oai/artifact-tool. */

export function polarPoint(cx, cy, radius, angleDegClockwiseFromTop) {
  const radians = (angleDegClockwiseFromTop - 90) * Math.PI / 180;
  return {
    x: cx + radius * Math.cos(radians),
    y: cy + radius * Math.sin(radians),
  };
}

export function readableRadialRotation(angleDegClockwiseFromTop) {
  let rotation = ((angleDegClockwiseFromTop % 360) + 360) % 360;
  if (rotation > 90 && rotation < 270) rotation += 180;
  return rotation % 360;
}

export function availableArcLength(radius, startDeg, endDeg) {
  return radius * Math.abs(endDeg - startDeg) * Math.PI / 180;
}

export function addRadialText(slide, options) {
  const {
    name,
    text,
    cx,
    cy,
    radius,
    startDeg,
    endDeg,
    fontFamily = 'Georgia',
    preferredFontSize = 14,
    minFontSize = 7,
    color = '#111111',
    bold = false,
    width = 170,
    height = 24,
    padding = 6,
  } = options;

  const middle = (startDeg + endDeg) / 2;
  const arc = availableArcLength(radius, startDeg, endDeg);
  const estimatedTextWidth = Math.max(1, text.length) * preferredFontSize * 0.55;
  const fitted = Math.min(preferredFontSize, preferredFontSize * Math.max(0, arc - padding) / estimatedTextWidth);
  if (fitted < minFontSize) {
    return { shape: null, omitted: true, reason: 'insufficient arc length', arcLength: arc };
  }

  const point = polarPoint(cx, cy, radius, middle);
  const rotation = readableRadialRotation(middle);
  const shape = slide.shapes.add({
    geometry: 'textbox',
    name,
    position: {
      left: point.x - width / 2,
      top: point.y - height / 2,
      width,
      height,
      rotation,
    },
    fill: 'none',
    line: { style: 'solid', fill: 'none', width: 0 },
  });
  shape.text = text;
  shape.text.style = {
    fontFamily,
    fontSize: fitted,
    bold,
    color,
    alignment: 'center',
    verticalAlignment: 'middle',
  };
  return { shape, omitted: false, fontSize: fitted, rotation, arcLength: arc };
}
